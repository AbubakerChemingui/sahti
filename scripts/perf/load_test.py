"""TC-PERF-04 and TC-PERF-05 (SRS §16.8): 100 people in a consultation at the same time, for 10 minutes.

Starts the app in a process of its own on a throwaway database, then walks 100 people through one consultation after the
other. Each one thinks for a few seconds before each answer, as a person does. Prints the server's own time per endpoint
(from its log), the error rate and the memory of the server.

    python scripts/perf/load_test.py                     # 100 people, 10 minutes
    python scripts/perf/load_test.py --people 20 --minutes 1
    python scripts/perf/load_test.py --logins 100        # that many people log in at the same moment, while 5 others answer

The people and the server share this machine, so a real server would do better. Only the requests per hour and per address
are raised: every person comes from the same address here.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import uuid
from collections import Counter, defaultdict
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parents[2]
PORT = 8099
BASE = f"http://127.0.0.1:{PORT}/api/v1"
ADULT = {"relation": "SELF", "fullName": "Load Test", "dateOfBirth": "1984-04-02", "sex": "M", "weightKg": 70,
         "smokingStatus": "NEVER", "alcoholUse": "NONE", "allergies": [], "allergiesNone": True, "conditions": [],
         "conditionsNone": True, "medications": [], "medicationsNone": True}
PEOPLE = [
    ("J'ai mal à la gorge et de la fièvre depuis 2 jours", {"Q_SORE_THROAT", "Q_FEVER", "Q_PAIN_SWALLOWING", "Q_AREA_NOSE_THROAT"}),
    ("عندي سيلان في الأنف وعطاس", {"Q_RUNNY_NOSE", "Q_SNEEZING", "Q_AREA_NOSE_THROAT"}),
    ("J'ai la diarrhée depuis hier", {"Q_LOOSE_STOOLS", "Q_STOMACH_CRAMPS", "Q_AREA_BELLY"}),
    ("J'ai mal à la tête comme un bandeau", {"Q_HEADACHE", "Q_HEAD_BAND"}),
    ("", {"Q_BREATHING_DIFFICULTY"}),
]


def start_server(folder: Path):
    env = {**os.environ, "SAHTI_DATABASE_URL": f"sqlite:///{folder / 'load.db'}", "SAHTI_LOG_FORMAT": "json",
           "SAHTI_PUBLIC_DEPLOYMENT": "false", "SAHTI_AUTH_REQUESTS_PER_MINUTE": "100000",
           "SAHTI_USER_REQUESTS_PER_MINUTE": "100000", "SAHTI_CONSULTATIONS_PER_HOUR": "100000"}
    log = open(folder / "server.log", "w", encoding="utf-8")   # noqa: SIM115 — lives as long as the server
    server = subprocess.Popen([sys.executable, "-m", "uvicorn", "app.main:app", "--app-dir", str(ROOT / "backend"),
                               "--port", str(PORT), "--log-level", "warning"], cwd=folder, env=env, stdout=log, stderr=log)
    for _ in range(100):
        try:
            if httpx.get(BASE + "/health", timeout=2).status_code == 200:
                return server
        except httpx.HTTPError:
            time.sleep(0.1)
    raise SystemExit("the server did not start: " + (folder / "server.log").read_text(encoding="utf-8")[-500:])


def memory_mb(pid: int, field: str) -> float:
    """VmRSS (now) or VmHWM (highest) of the server. Linux only, 0 elsewhere."""
    try:
        text = Path(f"/proc/{pid}/status").read_text()
    except OSError:
        return 0.0
    return int(re.search(field + r":\s+(\d+)", text).group(1)) / 1024


class Person:
    def __init__(self, client: httpx.AsyncClient, number: int, think: tuple, seen: Counter):
        self.client, self.think, self.seen = client, think, seen
        self.words, self.yes = PEOPLE[number % len(PEOPLE)]
        self.email, self.headers = f"{uuid.uuid4().hex}@example.tn", {}

    async def call(self, method: str, path: str, body=None, **headers):
        try:
            reply = await self.client.request(method, BASE + path, json=body, headers={**self.headers, **headers})
        except httpx.HTTPError as exc:
            self.seen["failed: " + type(exc).__name__] += 1
            raise
        self.seen["ok" if reply.status_code < 400 else f"error {reply.status_code}"] += 1
        reply.raise_for_status()
        return reply.json() if reply.content else None

    async def sign_up(self) -> None:
        reply = await self.call("POST", "/auth/register", {
            "email": self.email, "password": "correct-horse-1", "language": "fr", "isAdultConfirmed": True,
            "consent": {"granted": True, "textVersion": "c-1"}, "disclaimerVersion": "d-1"})
        self.headers = {"Authorization": "Bearer " + reply["accessToken"]}
        self.profile = (await self.call("POST", "/profiles", ADULT))["profileId"]

    async def log_in(self) -> None:
        await self.call("POST", "/auth/login", {"email": self.email, "password": "correct-horse-1"})

    async def consult(self) -> None:
        async def pause():
            await asyncio.sleep(random.uniform(*self.think))
        now = await self.call("POST", "/consultations", {"profileId": self.profile})
        url, step = f"/consultations/{now['consultationId']}", now["step"]
        if self.words:
            await pause()
            read = await self.call("POST", url + "/description", {"text": self.words})
            step = read["step"]
            if read["pendingStep"] == "CONVERTED_CONFIRMATION":
                await pause()
                items = [{"questionCode": c["questionCode"], "confirmed": True} for c in read["converted"]]
                step = (await self.call("POST", url + "/description/confirmations", {"items": items}))["step"]
        while step["type"] == "QUESTION":
            await pause()
            code = step["question"]["code"]
            value = 2 if step["question"]["answerType"] == "NUMBER" else ("YES" if code in self.yes else "NO")
            step = (await self.call("POST", url + "/answers", {"questionCode": code, "value": value},
                                    **{"Idempotency-Key": str(uuid.uuid4())}))["step"]
        await self.call("GET", url + "/result")
        await self.call("GET", f"/profiles/{self.profile}/consultations")
        self.seen["consultations finished"] += 1

    async def stay(self, until: float) -> None:
        await asyncio.sleep(random.uniform(0, self.think[1]))
        while time.monotonic() < until:
            try:
                await self.consult()
            except httpx.HTTPError:
                await asyncio.sleep(1)


def server_times(log: Path) -> dict:
    """latencyMs of each request event, per endpoint (ids are hashed as #… in the log)."""
    times = defaultdict(list)
    for line in log.read_text(encoding="utf-8").splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if isinstance(event, dict) and event.get("latencyMs") is not None:
            times[re.sub(r"#[0-9a-f]+", "{id}", event.get("endpoint", "?")).replace("/api/v1", "")].append(event["latencyMs"])
    return times


def pct(values: list, p: float) -> float:
    values = sorted(values)
    return values[min(len(values) - 1, round(p / 100 * (len(values) - 1)))]


async def drive(args, server) -> tuple:
    seen, memory = Counter(), []
    limits = httpx.Limits(max_connections=max(args.people, args.logins) + 10, max_keepalive_connections=max(args.people, args.logins) + 10)
    async with httpx.AsyncClient(limits=limits, timeout=60) as client:
        people = [Person(client, n, (args.think_min, args.think_max), seen) for n in range(args.logins or args.people)]
        others = [Person(client, n, (0.1, 0.3), seen) for n in range(5 if args.logins else 0)]
        for start in range(0, len(people + others), 4):   # the sign-ups come one after the other: they are not what is measured
            await asyncio.gather(*(p.sign_up() for p in (people + others)[start:start + 4]))
        ready = memory_mb(server.pid, "VmRSS")
        begin = time.monotonic()
        if args.logins:
            await asyncio.gather(*(p.log_in() for p in people), *(p.consult() for p in others))
        else:
            until = begin + args.minutes * 60

            async def watch():
                while time.monotonic() < until:
                    memory.append(memory_mb(server.pid, "VmRSS"))
                    await asyncio.sleep(5)
            await asyncio.gather(watch(), *(p.stay(until) for p in people))
        return seen, memory or [ready], ready, time.monotonic() - begin


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--people", type=int, default=100)
    parser.add_argument("--minutes", type=float, default=10)
    parser.add_argument("--think-min", type=float, default=3, help="seconds before an answer, at least")
    parser.add_argument("--think-max", type=float, default=8)
    parser.add_argument("--logins", type=int, default=0, help="only this: so many people log in at the same moment, while 5 others answer")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:   # Windows keeps the database open a moment
        server = start_server(Path(folder))
        try:
            seen, memory, ready, seconds = asyncio.run(drive(args, server))
            peak = memory_mb(server.pid, "VmHWM")
        finally:
            server.terminate()
            server.wait(20)
        times = server_times(Path(folder) / "server.log")
    if args.logins:
        times = {"POST /auth/login": times["POST /auth/login"],
                 "everything the others asked for": [ms for name, values in times.items() if "consultations" in name for ms in values]}
    requests = sum(n for name, n in seen.items() if name.startswith(("ok", "error", "failed")))
    bad = requests - seen["ok"]
    print(f"{args.logins or args.people} people, {seconds:.0f} s: {seen['consultations finished']} consultations finished, "
          f"{requests} requests ({sum(map(len, times.values())) / seconds:.0f} a second), {bad} refused or failed "
          f"({100 * bad / max(requests, 1):.2f} %)")
    print(f"memory of the server: {ready:.0f} MB before, {max(memory):.0f} MB at most during the run, {peak:.0f} MB at the peak")
    print(f"{'server time, ms':<52}{'calls':>7}{'p50':>7}{'p95':>7}{'max':>7}")
    for endpoint, values in sorted(times.items(), key=lambda kv: -len(kv[1])):
        print(f"{endpoint:<52}{len(values):>7}{pct(values, 50):>7}{pct(values, 95):>7}{max(values):>7}")


if __name__ == "__main__":
    main()
