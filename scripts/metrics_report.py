"""Print the metrics of SRS §15.2 from a JSON log of the server (NFR-OBS-02, ADR 0010).

Usage:  python scripts/metrics_report.py sahti.log
        python scripts/metrics_report.py - < sahti.log

The server writes JSON lines when SAHTI_LOG_FORMAT=json, the default in a public deployment. The metrics are
counted from its events (app/observability.py), so they cover whatever period the log covers.

Exit code 1 when one of the §15.8 alerts that fire on any single occurrence is present: a result shown with the
screening set incomplete (FR-47), or the failure guidance shown in place of a result (E-SYS-003). A scheduled job
can then warn.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.observability import read_events, summarize  # noqa: E402


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print(__doc__)
        return 2
    lines = sys.stdin if argv[0] == "-" else Path(argv[0]).read_text(encoding="utf-8").splitlines()
    metrics = summarize(read_events(lines))
    print(json.dumps(metrics, indent=2, ensure_ascii=False, sort_keys=True))
    for alert in metrics["alerts"]:
        print(f"ALERT: {alert}", file=sys.stderr)
    return 1 if metrics["alerts"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
