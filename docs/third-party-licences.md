# Licences of what Sahti uses

Sahti's own code is under the [MIT licence](../LICENSE). It does not cover what is listed here: each part keeps its own licence. Checked on 31 December 2026 from the installed packages and the files of the repository.

## In the app

| What | Version | Licence | Where |
|---|---|---|---|
| FastAPI, Starlette, Pydantic, Uvicorn | see [`requirements.txt`](../requirements.txt) | MIT, BSD-3-Clause, MIT, BSD-3-Clause | Server |
| cryptography | 51.0.1 | Apache-2.0 or BSD-3-Clause | Server |
| python-multipart | 0.0.32 | Apache-2.0 | Server |
| The packages that these need (anyio, h11, idna, click, cffi, typing-extensions…) | — | MIT, BSD, Apache-2.0, PSF-2.0 | Server |
| **GSAP**, ScrollTrigger, Flip | 3.15.0 | **[GreenSock standard licence](https://gsap.com/standard-license)**: free, also for commercial use, but **not open source**. It forbids a tool that competes with Webflow's no-code animation tools | `backend/web/vendor/` |
| Lenis | 1.3.27 | MIT | `backend/web/vendor/` |
| IBM Plex Sans Arabic, IBM Plex Mono, Archivo | — | SIL Open Font License 1.1 (texts in `backend/web/fonts/`) | `backend/web/fonts/` |
| Brand names of medicines sold in Tunisia | — | Facts taken from [ballouchi/medoc](https://github.com/ballouchi/medoc), a compilation of public lists. Names belong to their makers. **To check before a release:** whether the compilation may be reused | `terms.csv` |
| Common first names, common passwords | — | Written for Sahti by the AI assistant, not copied from a published list | `first_names.txt`, `common_passwords.txt` |

## For development only

| What | Licence |
|---|---|
| pytest, coverage, ruff, openpyxl, httpx | MIT, Apache-2.0, MIT, MIT, BSD-3-Clause |
| certifi (certificates, comes with httpx) | MPL-2.0 |
| Playwright, axe-core (browser tests) | Apache-2.0, MPL-2.0 |

No licence here asks Sahti to publish its own code under the same terms (no GPL).

## Written by AI

Most of the code and of the documents was drafted by Claude ([AI usage log](ai-usage-log.md)). Who owns such text is not settled in every country. The code was not compared with public repositories by a scanning tool; the libraries above are used as packages and not copied into the code.
