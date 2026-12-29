"""The two messages about an account: a reset code, and the notice that the password changed (API-04, API-31, ADR 0014).

They go out through the mailbox of the SAHTI_SMTP_* settings, always over TLS. Without these settings each message is
written to the folder `outbox` next to the database, so the reset can be tried on one computer without any mailbox.

SEC-11: the mail service receives an email address and a code, nothing about health. SEC-13: neither is ever logged.
"""
from __future__ import annotations

import logging
import os
import smtplib
import ssl
import time
import uuid
from email.headerregistry import Address
from email.message import EmailMessage
from email.utils import formatdate, make_msgid
from pathlib import Path

from app.config import Settings
from app.db import file_of

log = logging.getLogger("sahti")
TIMEOUT = 15          # seconds, for a mail server that does not answer
OUTBOX_MINUTES = 15   # a written message is deleted once its code is too old to be used
LEFT_TO_RIGHT = "\u200e"   # invisible: keeps the two halves of the code in order in an Arabic message

TEXTS = {   # drafts; Arabic needs native review (DQ-03)
    "fr": {
        "code": ("Sahti : votre code pour changer de mot de passe", """Bonjour,

Voici le code pour choisir un nouveau mot de passe Sahti :

{code}

Il est valable {minutes} minutes et ne sert qu'une fois. Ne le donnez à personne : Sahti ne vous le demandera jamais par téléphone ni par message.

Si vous n'avez rien demandé, ignorez ce message : votre mot de passe ne change pas.
"""),
        "changed": ("Sahti : votre mot de passe a été changé", """Bonjour,

Le mot de passe de votre compte Sahti vient d'être changé. Tous les appareils ont été déconnectés.

Si ce n'est pas vous, choisissez tout de suite un autre mot de passe avec « Mot de passe oublié ? » sur l'écran de connexion, et changez aussi celui de votre boîte mail.
"""),
    },
    "ar": {
        "code": ("صحتي: رمز تغيير كلمة المرور", """مرحبًا،

هذا رمز اختيار كلمة مرور جديدة لتطبيق صحتي:

{code}

الرمز صالح لمدة {minutes} دقيقة ويُستعمل مرة واحدة. لا تعطه لأي شخص: لن يطلبه منك صحتي أبدًا عبر الهاتف أو الرسائل.

إذا لم تطلب شيئًا، فتجاهل هذه الرسالة: كلمة مرورك لن تتغير.
"""),
        "changed": ("صحتي: تم تغيير كلمة المرور", """مرحبًا،

تم للتو تغيير كلمة مرور حسابك في صحتي، وتم تسجيل الخروج من كل الأجهزة.

إذا لم تكن أنت من فعل ذلك، فاختر فورًا كلمة مرور أخرى عبر «نسيت كلمة المرور؟» في شاشة الدخول، وغيّر أيضًا كلمة مرور بريدك الإلكتروني.
"""),
    },
}


class Mailer:
    def __init__(self, settings: Settings):
        self.settings = settings
        database = file_of(settings.database_url)
        self.outbox = database.parent / "outbox" if database else None

    @property
    def delivery(self) -> str:
        """EMAIL, or OUTBOX when no mailbox is set: the reset screen then says where to look."""
        return "EMAIL" if self.settings.smtp_host else "OUTBOX"

    def send_code(self, email: str, language: str, code: str, minutes: int) -> None:
        shown = f"{LEFT_TO_RIGHT}{code[:4]} {code[4:]}"
        self._send(email, language, "code", code=shown, minutes=minutes)

    def send_changed(self, email: str, language: str) -> None:
        self._send(email, language, "changed")

    def _send(self, email: str, language: str, kind: str, **values) -> None:
        """Called after the reply has gone out, so nothing here can reach the caller: a failure is logged by its type
        only, since the text of a mail server's error can hold the address."""
        try:
            subject, body = TEXTS[language][kind]
            message = EmailMessage()
            message["Subject"], message["Date"] = subject, formatdate()
            message["From"] = self.settings.mail_from or "Sahti <sahti@localhost>"
            message["To"] = Address(addr_spec=email)   # one address, never a list
            message["Message-ID"] = make_msgid(domain="sahti.invalid")   # not the name of this computer
            message["Auto-Submitted"] = "auto-generated"   # no holiday reply comes back
            message["Content-Language"] = language
            message.set_content(body.format(**values))
            self._by_smtp(email, message) if self.settings.smtp_host else self._to_outbox(message, kind)
        except Exception as exc:
            log.error("the %s message could not be sent: %s", kind, type(exc).__name__)

    def _by_smtp(self, email: str, message: EmailMessage) -> None:
        s = self.settings
        context = ssl.create_default_context()   # checks the certificate and the name of the server
        if s.smtp_port == 465:
            connection = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, timeout=TIMEOUT, context=context)
        else:
            connection = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=TIMEOUT)
        with connection as smtp:
            if s.smtp_port != 465:
                smtp.starttls(context=context)   # raises when the server offers no TLS: then nothing is sent
            if s.smtp_user:
                smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(message, to_addrs=[email])

    def _to_outbox(self, message: EmailMessage, kind: str) -> None:
        if self.outbox is None:
            log.warning("no mailbox and no folder for the %s message: it is lost", kind)
            return
        self.outbox.mkdir(mode=0o700, exist_ok=True)
        self.tidy()
        name = f"{time.strftime('%Y-%m-%d-%Hh%M-%S')}-{kind}-{uuid.uuid4().hex[:4]}.txt"
        text = (f"À / إلى : {message['To']}\n{message['Subject']}\n\n{message.get_content()}")
        with os.fdopen(os.open(self.outbox / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w",
                       encoding="utf-8") as out:
            out.write(text)
        log.info("no mailbox is set: the message is in %s", Path("outbox") / name)

    def tidy(self) -> None:
        """Messages hold an address and a code: they go when the code is too old."""
        if self.outbox is None or not self.outbox.is_dir():
            return
        for file in self.outbox.glob("*.txt"):
            if time.time() - file.stat().st_mtime > OUTBOX_MINUTES * 60:
                file.unlink(missing_ok=True)
