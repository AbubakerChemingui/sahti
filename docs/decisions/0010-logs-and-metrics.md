# 10. Structured log events, and metrics counted from them

- **Status:** Accepted
- **Date:** 2026-12-13

## Context

- **NFR-OBS-01 / §15.1:** every request and every consultation step writes a structured event. It holds a `traceId`, the endpoint, status, latency, `consultationHash`, data and model versions, result type and error code. It must never hold a `userHash`, so results cannot be grouped per person (EV1 F-05), and never P2 or P3 data (NFR-09).
- **NFR-OBS-02 / §15.2:** about 16 metrics are "collected and viewable for at least the last 30 days". The SRS does not say where.
  - The design (SDD §7.1) counts metrics from domain events, apart from the business code, as "Logs · basic metrics" from a hosted pilot.
  - The host is not chosen yet (OQ-08), and the budget is zero.
- One metric matters most: results shown under a danger notice, per level. It is the safeguard of RE risk R-17 (a danger sign lets the consultation continue).
- One must stay at 0: results shown with the screening set incomplete (FR-47).

Before this change the request log line was plain text, and a consultation step logged nothing.

## Decision

1. **Events (`app/observability.py`).**
   - Each event is a log record that carries the event name and its fields.
   - The fields must be in a fixed list (`FIELDS`): codes, counts, hashes and versions. Any other field is dropped and reported as a warning, so a mistake cannot write a value that must not reach the logs.
   - The request's `traceId` is added to every event (§15.3).
2. **What is written.**
   - `request`: endpoint with ids hashed, status, latency, trace id, and the §14 error code of an error reply.
   - `consultation.started`: language, and the number of uncoded profile items.
   - `consultation.step`, one per step: own words, confirm, answer, undo, acknowledge. Each holds the new sign codes and the danger level. Counts only: items converted, confirmed or rejected; a danger word confirmed or denied. Never the text or an answer.
   - `consultation.completed`, when a step ends the consultation:
     - result type and the danger level it was shown under;
     - number of questions and stop reason;
     - whether the FR-47 screening set was complete (`screeningComplete`);
     - the illness code and confidence (the classifier output §15.5 allows), and how many reasons were shown (FR-21);
     - prescription flag and the illnesses whose pattern matched, `noSafeMedicine`, and the exclusions as reason codes: the rule's code (`CR1`, `RR1`…), `SAME_INGREDIENT` or `UNCODED_ITEM`. The codes stay out of the API reply, which keeps its reason text.
   - `consultation.abandoned` (expiry) and `consultation.result_failed` (E-SYS-003).
   - A request answered from its Idempotency-Key writes no step event, so nothing is counted twice.
   - Events are written after the step is saved. An error while writing one is logged (type and place only) and
     never fails the step: own words and an acknowledgement carry no Idempotency-Key, so they could not be sent again.
3. **Format.**
   - `SAHTI_LOG_FORMAT=json` writes one JSON object per line (§15.1). It is the default in a public deployment.
   - The local demo keeps readable text lines.
   - The JSON format never writes a traceback: its last line is the exception's message, which can hold a value (NFR-09).
4. **Metrics are counted from the events.** `observability.summarize` computes the §15.2 metrics, and `scripts/metrics_report.py` prints them from a log file.
   - The metrics need no table, endpoint or service of their own. They cover whatever period the log keeps (§15.1: 30 days).
   - The report exits with code 1 when an "any occurrence" alert of §15.8 is present: a result with the screening set incomplete, or E-SYS-003.
5. **Not chosen:**
   - **A metrics endpoint or counters table.** It would be an API the SRS does not list. Counters in memory would also differ between server processes.
   - **A metrics service such as Prometheus.** No host is chosen, and the budget is zero.

## Consequences

- Every step can be followed by its `traceId`. A consultation's events share a `consultationHash`, but nothing links them to an account.
- Not done yet:
  - **Where the logs, and so the metrics, are kept for 30 days in a pilot**, and how alerts reach someone. That depends on the host (OQ-08). TODO(abubaker).
  - **§15.4 model monitoring, §15.6 quotas and §15.7 per-component timing.** These belong with the trained models (Phase 3) and the hosting (Phase 5).
  - **The §15.8 alerts that need a time window** (5xx rate, latency, drift). They need the monitoring tool of the host.
- uvicorn's own start and stop lines keep its text format. The metrics report skips any line that is not JSON.
