# 11. Stricter lint rules and a complexity limit

- **Status:** Accepted
- **Date:** 2026-12-20

## Context

- The lint step (`ruff check .`) only ran pyflakes and a few pycodestyle error rules (E4, E7, E9, F).
- A stricter run found 45 problems in the code. Some were likely bugs: 8 closures that captured a loop variable (`B023`), `zip()` calls that hide unequal lengths (`B905`) and 3 implicit `return None` (`RET503`).
- Five functions had a cyclomatic complexity of 30 or more (radon D–F). Four were in safety-relevant code: `observability.summarize` (60), `clinical.load_files` (34), `rules.recommend` (33) and `profiles.validate` (31). Long functions like these are hard to review, and the course rubric grades code quality.

## Decision

1. `ruff.toml` adds **B** (bugbear), **C4**, **SIM**, **UP** (Python 3.10 syntax), **PIE**, **RET** and **C901** with `max-complexity = 15`.
2. Every finding is fixed, not silenced. The only exceptions are listed in `ruff.toml`, each with its reason:
   - `main.py` (`create_app` holds every route as a closure);
   - the one-off review-pack generator.
3. FastAPI's `Depends`, `Security`, `Query`, `Header` and `Body` are declared as immutable calls, so `B008` does not flag the framework's normal style.
4. Every refactor that changes the structure of safety code must prove that it changes no result. Each one was compared with the old code on thousands of random inputs before it was merged. The report gives the method and the numbers.

## Consequences

- New code above complexity 15, or with one of these bug patterns, fails CI.
- `create_app` is still one large function. Splitting it into `APIRouter` modules is the next refactor (report §5). **Done on 2026-12-27** (report §9): the exception for `main.py` is gone.
- Details and measurements: [`docs/refactor-optimization-report.md`](../refactor-optimization-report.md).
