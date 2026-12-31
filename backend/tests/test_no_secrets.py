"""SEC-07: no key, token, database or private setting is in the repository. It is public, so one commit is enough to leak it."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NEVER = re.compile(r"(^|/)(\.env(\.(?!example$)\w+)?|id_(rsa|ed25519)|.*\.(key|pem|p12|pfx|db|sqlite3?))$")
SECRETS = {
    "private key": r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----",
    "GitHub token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36}|github_pat_\w{60,})",
    "AWS key": r"\bAKIA[0-9A-Z]{16}\b",
    "Google key": r"\bAIza[0-9A-Za-z_-]{35}",
    "key of an AI or a payment service": r"\bsk[-_](?:ant|proj|live|test)?[-_]?[A-Za-z0-9_-]{24,}",
    "mail password": r"(?m)^\s*SAHTI_SMTP_PASSWORD[ \t]*=[ \t]*(?!password-of-the-mailbox)[^\s#]",
    "sign-in token": r"\beyJ[A-Za-z0-9_-]{15,}\.eyJ[A-Za-z0-9_-]{15,}\.[A-Za-z0-9_-]{20,}",
}


@pytest.mark.parametrize("name, leaked", [
    (".env", True), ("backend/.env.local", True), ("sahti.key", True), ("sahti.db", True), ("deploy/id_rsa", True), (".env.example", False),
    ("backend/app/vault.py", False), ("docs/images/key.png", False)])
def test_the_names_of_private_files_are_known(name, leaked):
    assert bool(NEVER.search(name)) is leaked


@pytest.mark.parametrize("text", [
    "-----BEGIN RSA " + "PRIVATE KEY-----", "token = 'ghp_" + "a1B2" * 9 + "'", "AKIA" + "ABCDEFGHIJKLMNOP", "sk-ant-" + "api03-abcdefghijklmnopqrstuv",
    "SAHTI_SMTP_PASSWORD=" + "hunter2", "eyJ" + "a" * 20 + ".eyJ" + "b" * 20 + "." + "c" * 30])
def test_a_secret_would_be_seen(text):
    assert any(re.search(pattern, text) for pattern in SECRETS.values())


def test_sec_07_no_secret_is_in_the_repository():
    if not (ROOT / ".git").exists() or not shutil.which("git"):
        pytest.skip("not a git checkout")
    names = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode().split("\0")[:-1]
    assert len(names) > 200
    assert [name for name in names if NEVER.search(name)] == []
    found = []
    for name in names:
        path = ROOT / name
        if path.is_file():
            text = path.read_bytes().decode("utf-8", errors="ignore")
            found += [f"{name}: {what}" for what, pattern in SECRETS.items() if re.search(pattern, text)]
    assert found == []
