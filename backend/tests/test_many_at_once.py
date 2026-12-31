"""TC-PERF-05 in small (NFR-05, NFR-02a): many people in a consultation at the same moment.

The full measure, 100 people for 10 minutes, is scripts/perf/load_test.py. Its numbers are in
docs/refactor-optimization-report.md, section 8.
"""
import os
import threading
import time
from statistics import mean

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.test_api import keyed, new_profile, register

PEOPLE = 20
COMPLAINTS = [{"Q_AREA_NOSE_THROAT", "Q_SORE_THROAT", "Q_PAIN_SWALLOWING"}, {"Q_AREA_NOSE_THROAT", "Q_RUNNY_NOSE", "Q_SNEEZING"},
              {"Q_AREA_BELLY", "Q_LOOSE_STOOLS", "Q_STOMACH_CRAMPS"}, {"Q_HEADACHE", "Q_HEAD_BAND"}, {"Q_CHEST_PAIN"}]


@pytest.fixture()
def client(tmp_path):
    return TestClient(create_app(Settings(
        database_url=f"sqlite:///{tmp_path}/many.db", public_deployment=False, encryption_secret="test-only-key",
        clinical_bundle="demo_v2", auth_requests_per_minute=1000, consultations_per_hour=1000)))


def consultation(client, headers, profile_id, complaints, seconds: list) -> dict:
    """One whole consultation. Returns what the person reads at the end, and adds the time of each request."""
    def send(method, path, status, **kwargs):
        start = time.perf_counter()
        reply = client.request(method, "/api/v1" + path, **kwargs)
        seconds.append(time.perf_counter() - start)
        assert reply.status_code == status, reply.text
        return reply.json()

    begun = send("POST", "/consultations", 201, json={"profileId": profile_id, "pregnancyReconfirmed": "NO"}, headers=headers)
    path, step = f"/consultations/{begun['consultationId']}", begun["step"]
    while step["type"] == "QUESTION":
        code = step["question"]["code"]
        value = 2 if code == "Q_DURATION_DAYS" else "YES" if code in complaints else "NO"
        step = send("POST", path + "/answers", 200, json={"questionCode": code, "value": value}, headers=keyed(headers))["step"]
    result = send("GET", path + "/result", 200, headers=headers)
    return {k: v for k, v in result.items() if k not in ("consultationId", "startedAt", "completedAt")}


def test_tc_perf_05_twenty_people_at_once_each_get_what_they_get_alone(client):
    people = []
    for number in range(PEOPLE):
        headers, _ = register(client)
        profile_id = new_profile(client, headers, fullName="Person " + chr(ord("A") + number), weightKg=45 + 3 * number)
        people.append((headers, profile_id, COMPLAINTS[number % len(COMPLAINTS)]))
    one_by_one = []
    alone = [consultation(client, *person, one_by_one) for person in people]
    assert len({str(result) for result in alone}) == PEOPLE   # all different, so a mix-up would show

    together, seconds, start = [None] * PEOPLE, [], threading.Barrier(PEOPLE)

    def one(number):
        start.wait()
        together[number] = consultation(client, *people[number], seconds)
    threads = [threading.Thread(target=one, args=(number,)) for number in range(PEOPLE)]
    [t.start() for t in threads]
    [t.join() for t in threads]

    assert together == alone
    p95 = sorted(seconds)[int(0.95 * len(seconds))]
    if os.environ.get("CI") and os.name == "posix":   # NFR-02a is for a server, so it is checked where the machine is known
        assert p95 <= 0.8, f"NFR-02a: 95 % of the requests within 800 ms, measured {p95 * 1000:.0f} ms"
    # On any computer, even one with a slow disk: nobody waits much longer than in a queue of twenty. Measured: 1 to 1.3 times.
    queue = PEOPLE * mean(one_by_one)
    assert p95 <= 3 * queue, f"95 % of the requests take up to {p95 * 1000:.0f} ms, a queue would take {queue * 1000:.0f} ms"
