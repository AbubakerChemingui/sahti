# 14. Make a stolen database unreadable, and reset a password by email

- **Status:** Accepted (`I11-Q13`: the owner asked for both). The values marked ◆ are the analyst's and can be changed in one line.
- **Date:** 2026-12-27

## Context

The owner asked that "the data of the users is protected, emails, passwords, medical records, all of them", and that a user can reset a password "after getting a verification by his email". The SRS left the reset open (API-04, OQ-13).

A copy of the database was attacked first, without the key. This is what it gave:

| Finding | Why |
|---|---|
| Every email | Stored as text |
| **10 of 10 medical answers** | The hash kept for repeated requests (§14.3) had no key: hashing each question with each answer and comparing is enough |
| The type of each result (illness, referral…) | Stored as text |
| The illness of a person | The log names the illness with a hash of the consultation's id, and that hash had no key either |
| The email of a deleted account | SQLite only marks deleted data as free |
| Everything, on an installation without a `.env` | The default key was in the public code |

Passwords (scrypt, a salt each) and health records (AES-256-GCM) resisted.

## Decision

### Stored data (`app/vault.py`)

1. **One secret, one key per use.** Records, lookups and log hashes each have a key derived from `SAHTI_FIELD_ENCRYPTION_KEY`.
2. **Emails are sealed.** An account is found by an HMAC of its email.
3. **No hash without a key** over something short enough to guess: requests sent again, consultation ids in the log, reset codes.
4. **A record only opens in its own place.** Its table, id and owner are authenticated with it, so copying somebody's record to another account gives an error, not their data.
5. **The row says only that a consultation is over.** How it ended is in the sealed state.
6. **Deleted means overwritten** (`secure_delete`), and only the computer account that runs the server can open the file.
7. **A local installation makes its own random keys** at its first start: `sahti.key`, next to `sahti.db`, ignored by git. A public deployment must bring keys of at least 32 characters and refuses to start without them.
8. **The server refuses to start with a key that does not open the database.** A database made before is sealed again at the first start, all of it or nothing. The key is changed the same way, with the former one in `SAHTI_FIELD_ENCRYPTION_KEY_OLD` for one start (SEC-06).

### Passwords

9. A password that everyone tries first is refused (`E-VAL-004`): common words with a few digits, 12345678, the person's own email.
10. A password hashed with older parameters is hashed again at the next login.

### Reset (API-04, API-31)

11. **A code of 8 digits by email**, not a link: it also works when the email is read on another device, and nothing secret is in an address. ◆ It is valid 15 minutes, serves once and allows 5 tries; ◆ 3 codes an hour for one email. Someone who tries without rest needs 760 years on average.
12. **The reset does not tell who has an account.** An email without one gets the same reply, the same work, the same limits and the same errors; the message leaves after the reply.
13. After a reset every device is signed out, the lockout ends, the change is audited (`PASSWORD_CHANGED`) and the owner is told by email. The user then logs in: the reset itself opens nothing.
14. **The message says nothing about health.** The mail service gets an address and a code (SEC-11). Neither is ever logged.
15. **Any mailbox with SMTP over TLS** (`SAHTI_SMTP_*`), so no paid service is needed. Without one, messages are written to the folder `outbox` next to the database and the screen says so. A public deployment refuses to start without a mailbox.

Points 11 to 13 follow the [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html), except one: it asks to type the new password twice, and SCR-03 shows it on demand instead.

## Consequences

- The attack above now gives nothing: `test_data_at_rest.py` repeats it, with one test per finding. `test_password_reset.py` covers the reset.
- **A stolen copy still shows** how many accounts, profiles and consultations there are, which ones belong together, their dates and language, that a profile is the user's own or a child's, and which consultations are open.
- **Whoever holds the database and the key reads everything.** On one computer both are in the same folder; a public server must keep the key in the host's secret store.
- **Losing the key loses the data.** There is no back door.
- **Whoever reads the mailbox can take the account.** This is true of every reset by email. The address is not confirmed at sign-up yet ([#60](https://github.com/AbubakerChemingui/sahti/issues/60)): until then the form only points out a likely slip ("gmial.com"). This must be done before real patients use the app.
- The sign-up form still says when an email already has an account (E-AUTH-004, asked by the SRS), at most 10 times a minute per address. Hiding it needs the confirmation of [#60](https://github.com/AbubakerChemingui/sahti/issues/60) too.
- On a home network the page is served without encryption (`http://192.168…`). TLS comes with the hosting ([#59](https://github.com/AbubakerChemingui/sahti/issues/59)); until then, use invented accounts on a phone.
- Everyone who was signed in must log in again once after this update, because the token key changes.

## Alternatives considered

- **Encrypt the whole database file** (SQLCipher). One more native dependency, and it does not help against a stolen dump of a running PostgreSQL later. The sealed fields move to PostgreSQL unchanged.
- **A key derived from the user's password.** The server could then not read the records at all, but a forgotten password would lose the medical history, which is the opposite of what was asked.
- **A reset link.** Longer secret, no typing. It leaves the secret in the browser history and in the address, and opens in the mail app's browser instead of the app.
- **A paid email service.** Not needed for this volume, and it adds a third party that sees the addresses.
