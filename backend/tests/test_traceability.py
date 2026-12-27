"""docs/traceability.md links every requirement to its tests. A page like that goes stale in silence, so this checks it."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PAGE = (ROOT / "docs" / "traceability.md").read_text(encoding="utf-8")
SRS = (ROOT / "docs" / "reference" / "SRS.md").read_text(encoding="utf-8")
ROWS = [[cell.strip() for cell in line.strip("|\n").split("|")] for line in PAGE.splitlines()
        if re.match(r"\| (FR|NFR|AI)-\d\d \|", line)]
DONE, PARTLY, OPEN = "✅", "🟡", "⏳"


def test_every_requirement_of_the_srs_is_on_the_page_once():
    matrix = SRS[SRS.index("## 18. Requirements Traceability Matrix"):]
    wanted = re.findall(r"^\| ((?:FR|NFR|AI)-\d\d) \|", matrix, re.M)
    assert len(wanted) == 91 and sorted(r[0] for r in ROWS) == sorted(wanted)


def test_every_test_named_for_a_requirement_exists():
    missing = []
    for requirement, _title, _status, tests, _note in ROWS:
        for cited in re.findall(r"`([^`]+)`", tests):
            file, _, name = cited.partition("::")
            path = ROOT / ("backend/tests" if name else "e2e/tests") / file
            if not path.exists() or f"def {name}(" not in path.read_text(encoding="utf-8") and name:
                missing.append(f"{requirement}: {cited}")
    assert missing == []


def test_a_requirement_that_is_not_finished_says_what_is_missing():
    for requirement, _title, status, tests, note in ROWS:
        assert status in (DONE, PARTLY, OPEN), requirement
        if status == DONE:
            assert tests != "—" or note, f"{requirement} is marked done, but nothing shows it"
        else:
            assert note and "/issues/" in note, f"{requirement} is not finished and points to no issue"


def test_the_totals_at_the_top_are_right():
    count = {s: sum(r[2] == s for r in ROWS) for s in (DONE, PARTLY, OPEN)}
    assert f"**{count[DONE]} of {len(ROWS)} done, {count[PARTLY]} partly, {count[OPEN]} open.**" in PAGE
