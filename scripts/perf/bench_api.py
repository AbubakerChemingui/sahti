"""API latency and memory benchmark for the refactor & optimization report (docs/refactor-optimization-report.md).

Runs N complete consultations in-process (FastAPI TestClient, fresh SQLite file, DRAFT demo data) and prints,
per endpoint, the median and 95th-percentile server time, plus the peak Python memory of the whole run
(tracemalloc). Nothing leaves the machine. Usage, from the repo root:

    python scripts/perf/bench_api.py            # 30 consultations
    python scripts/perf/bench_api.py --runs 100 --json out.json

The numbers depend on the machine: compare runs made on the same machine, one after the other.
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import statistics
import sys
import tempfile
import time
import tracemalloc
import uuid
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))

ADULT = {"relation": "SELF", "fullName": "Bench User", "dateOfBirth": "1990-04-02", "sex": "F", "weightKg": 62,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "pregnancyStatus": "NO", "breastfeedingStatus": "NO",
         "allergies": [], "allergiesNone": True, "conditions": [], "conditionsNone": True,
         "medications": [], "medicationsNone": True}
# One script per demo illness, so every path of the classifier and the rules engine is exercised.
SCRIPTS = [
    ("J'ai le nez qui coule, j'éternue et je tousse depuis 2 jours", {"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_COUGH"}),
    ("J'ai mal à la gorge et de la fièvre depuis 2 jours, je ne tousse pas", {"Q_SORE_THROAT", "Q_FEVER"}),
    ("J'ai mal à la tête comme un bandeau", {"Q_HEADACHE", "Q_HEAD_BAND"}),
    ("J'ai la diarrhée depuis hier", {"Q_DIARRHEA"}),
    ("J'ai des brûlures d'estomac après les repas", {"Q_HEARTBURN"}),
]


def _client():
    os.environ.setdefault("SAHTI_DATABASE_URL", "sqlite:///" + str(Path(tempfile.mkdtemp()) / "bench.db"))
    os.environ.setdefault("SAHTI_USER_REQUESTS_PER_MINUTE", "100000")
    os.environ.setdefault("SAHTI_CONSULTATIONS_PER_HOUR", "100000")
    os.environ.setdefault("SAHTI_AUTH_REQUESTS_PER_MINUTE", "100000")
    # Request and event logs stay on (their cost is part of every request) but are written to nowhere.
    logging.basicConfig(stream=open(os.devnull, "w"), level=logging.INFO, force=True)  # noqa: SIM115 — lives as long as the run
    logging.getLogger("httpx").setLevel(logging.WARNING)
    from fastapi.testclient import TestClient

    from app.main import create_app
    return TestClient(create_app())


def run(runs: int) -> dict:
    client = _client()
    times: dict[str, list[float]] = defaultdict(list)

    def call(label: str, method: str, url: str, **kw):
        start = time.perf_counter()
        response = client.request(method, url, **kw)
        times[label].append((time.perf_counter() - start) * 1000)
        if response.status_code >= 400:
            raise SystemExit(f"{label}: HTTP {response.status_code} {response.text[:200]}")
        return response.json() if response.content else None

    tracemalloc.start()
    wall = time.perf_counter()
    for i in range(runs):
        text, yes = SCRIPTS[i % len(SCRIPTS)]
        body = {"email": f"{uuid.uuid4().hex[:10]}@example.tn", "password": "correct-horse-1", "language": "fr",
                "isAdultConfirmed": True, "consent": {"granted": True, "textVersion": "c-1"},
                "disclaimerVersion": "d-1"}
        token = call("POST /auth/register", "POST", "/api/v1/auth/register", json=body)["accessToken"]
        headers = {"Authorization": "Bearer " + token}
        pid = call("POST /profiles", "POST", "/api/v1/profiles", json=ADULT, headers=headers)["profileId"]
        cid = call("POST /consultations", "POST", "/api/v1/consultations",
                   json={"profileId": pid, "pregnancyReconfirmed": "NO"}, headers=headers)["consultationId"]
        described = call("POST /description", "POST", f"/api/v1/consultations/{cid}/description",
                         json={"text": text}, headers=headers)
        items = [{"questionCode": c["questionCode"], "confirmed": True} for c in described.get("converted") or []]
        step = call("POST /confirmations", "POST", f"/api/v1/consultations/{cid}/description/confirmations",
                    json={"items": items}, headers=headers)["step"]
        while step["type"] == "QUESTION":
            code = step["question"]["code"]
            value = 2 if code == "Q_DURATION_DAYS" else ("YES" if code in yes else "NO")
            step = call("POST /answers", "POST", f"/api/v1/consultations/{cid}/answers",
                        json={"questionCode": code, "value": value},
                        headers={**headers, "Idempotency-Key": str(uuid.uuid4())})["step"]
        call("GET /result", "GET", f"/api/v1/consultations/{cid}/result", headers=headers)
        call("GET /history", "GET", f"/api/v1/profiles/{pid}/consultations", headers=headers)
    wall = time.perf_counter() - wall
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    def pct(values, p):
        values = sorted(values)
        return values[min(len(values) - 1, round(p / 100 * (len(values) - 1)))]

    endpoints = {label: {"calls": len(v), "p50_ms": round(statistics.median(v), 2), "p95_ms": round(pct(v, 95), 2)}
                 for label, v in times.items()}
    return {"runs": runs, "endpoints": endpoints, "wall_s": round(wall, 2),
            "peak_mem_mb": round(peak / 1024 / 1024, 2),
            "answers_per_consultation": round(len(times["POST /answers"]) / runs, 2)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--json", help="also write the result to this file")
    args = parser.parse_args()
    result = run(args.runs)
    print(f"{result['runs']} consultations in {result['wall_s']} s, peak Python memory {result['peak_mem_mb']} MB, "
          f"{result['answers_per_consultation']} answers per consultation")
    print(f"{'endpoint':<26}{'calls':>7}{'p50 ms':>10}{'p95 ms':>10}")
    for label, e in result["endpoints"].items():
        print(f"{label:<26}{e['calls']:>7}{e['p50_ms']:>10}{e['p95_ms']:>10}")
    if args.json:
        Path(args.json).write_text(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
