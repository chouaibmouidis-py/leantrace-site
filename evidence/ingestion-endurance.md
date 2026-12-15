# Ingestion endurance: measured results

Campaign: December 8–9, 2026. All timestamps below are UTC.

LeanTrace was exercised with three public HTTP sources and a synthetic message stream
message stream. The campaign checked reception into Raw, file integrity,
independent source progress, repeated delivery and planned checkpoint handovers.
It did not exercise the full Silver/Gold processing pipeline.

## Results by environment

| Environment | Observed duration | HTTP results | Synthetic message stream results | Completion |
| --- | --- | --- | --- | --- |
| GitHub Actions, Ubuntu runners | 22 active hours across four 330-minute legs | USGS 264 verified; NOAA NWS 264 verified; NASA EONET 263 verified and one read timeout | 15,840 verified deliveries; 264 repeated-delivery checks | All four ingestion legs finished; checkpoints saved |
| Cloud instance, 2 vCPU and 2 GiB RAM | 5 h 30 | 66 verified responses per source; no HTTP or transport errors found | 3,960 verified deliveries | Normal finish and checkpoint verified over SSH on December 8 |
| Local macOS | About 5 h 47 between first and last logged events | 58 verified responses per source; one connection error per source | 3,527 verified deliveries; 59 repeated-delivery checks | Incomplete: no finish event or final checkpoint; process no longer active at review |

These durations are separate observations. They must not be added together to
claim a single uninterrupted run. Four GitHub legs provide 22 active hours, not
24 continuous hours in one process. Cloud status here refers to the completed run
already inspected; the later SSH timeout does not establish its current state.

## Four GitHub legs, one sequence of checkpoints

| Leg | Start | Finish | NASA verified / errors | Message stream deliveries | Gap before leg |
| --- | --- | --- | --- | --- | --- |
| 1 | Dec 8, 13:35:12 | Dec 8, 19:05:12 | 66 / 0 | 3,960 | — |
| 2 | Dec 8, 19:05:32 | Dec 9, 00:35:32 | 65 / 1 | 3,960 | 20.17 s |
| 3 | Dec 9, 00:45:31 | Dec 9, 06:15:31 | 66 / 0 | 3,960 | 598.71 s |
| 4 | Dec 9, 06:15:50 | Dec 9, 11:45:50 | 66 / 0 | 3,960 | 19.42 s |

USGS and NOAA each recorded 66 verified responses in every leg. All four legs
ended with zero tracked ingestion reservations. Reservations are admission
accounting, not a measurement of actual process RAM.

The archived events contain contiguous synthetic message stream positions within each
leg. Each following leg starts with exactly the counters saved by the preceding
leg. The final synthetic sequence counter is 15,840. This check concerns the
simulated stream, not a live message stream broker or messages arriving during handover.

The [machine-readable evidence summary](evidence/ingestion-2026-12-08.json)
records counters, checkpoint boundaries, incident details and artifact IDs.
It was derived from the four archived event logs and checkpoints. The original
runs are in a private qualification repository; readers of this public summary
do not automatically have access to those archives.

## A timeout without termination of the ingestion run

At December 8, 20:00:52 UTC, NASA EONET polling recorded a `ReadTimeout` at
sequence 77. Its leg still reached its finish event. USGS, NOAA and the simulated
stream completed their expected cycles. The exception identifies an observed
communication failure; it does not establish whether its cause was the provider,
the network or the runner.

The polling loop records the failed attempt, advances its attempt counter and
continues at its normal cadence. This campaign does not demonstrate recovery of
the response missed at that moment, immediate retries or exponential backoff.
A later successful poll can contain different source data.

The original qualification report required 66 successful responses per API.
It correctly rejected leg 2's completeness result and prevented legs 3 and 4
from starting. The workflow was then changed to keep reporting qualification
issues without blocking later legs. A recovery run restored leg 2's checkpoint
and completed legs 3 and 4. The resulting handover gap remains part of the record.
The original failed report has not been reclassified as a success.

Locally, three `ConnectError` events were logged together at 21:58:34 UTC.
All three sources subsequently produced verified responses. The later absence
of a finish event remains unexplained by the available evidence.

## What integrity and replay mean in this campaign

For each successful HTTP poll, the harness rereads the published Raw file and
compares its SHA-256 and byte count with the receiver's result. This verifies
agreement between received and stored bytes; it does not validate the business
meaning or completeness of the provider response.

The synthetic producer delivers one JSON payload every five seconds, alternating
between two partitions. Its commit callback checks the persisted bytes before
accepting offset confirmation. Once every 60 new messages, the harness repeats
the same delivery and checks that the existing path and inode are reused.

The 264 repeated-delivery checks therefore demonstrate this adapter behavior
inside each runner. They are not 264 reconstructions of Silver or Gold, and they
do not establish byte-identical output across operating systems. New runners
restore counters, not the previous runner's Raw directory.

## Reproduction protocol

The qualification repository uses a locked environment with uv 0.13.0. The
initial GitHub legs ran commit `f765e51c89e2b124c60b95317328c6fc00245893`;
the recovery legs ran `96525ea387100f0929b18ba2a4ef50a0c2290be4`, which changed
the workflow orchestration. Preserve this version distinction when reporting
these results.

In an authorized checkout of that repository:

```sh
uv run --locked --no-dev python labs/ingestion/soak.py \
  --minutes 330 --output results/leg-1
uv run --locked --no-dev python labs/ingestion/soak.py \
  --minutes 330 --output results/leg-2 \
  --resume-from results/leg-1/checkpoint.json
```

Use a new output directory for each leg. The harness polls USGS earthquakes,
NASA EONET open events and NOAA NWS's latest KJFK observation every five minutes.
Public responses change: counts and behavior can be compared across runs, but
fresh API responses are not a fixed replay fixture. The sandbox code in this
public repository is a separate example and does not include this private harness.

GitHub artifacts retain `events.jsonl` and `checkpoint.json` for seven days under
the campaign's configured retention. Raw payloads were verified on each runner
but were not included in those uploaded archives. A full offline reconstruction
requires retaining the original Raw bytes separately.

## Memory evidence and next qualification work

Spot observations found approximately 20 MiB Process RSS locally and about
44 MiB during an earlier cloud observation. These are snapshots, not comparable
full-run curves. No continuous RSS series was captured for this campaign.
We make no zero-leak claim or whole-pipeline memory claim from these results.

## Update: 66 hours in one process on cloud (December 9–12, 2026)

A second cloud instance run (server operating system, application 3.12.15, harness commit
`521810c`) ran the same four flows in one process from 2026-12-09 20:03:43 to
2026-12-12 14:01:09 UTC (65 h 57 min). Structured summary:
`ingestion-2026-12-09-aws.json`.

| Metric | Recorded value |
| --- | --- |
| USGS / NOAA NWS / NASA EONET verified | 792 / 792 / 792 |
| HTTP or transport errors | 0 |
| Polling cadence | Median 300 s per source; longest interval 327 s (NASA) |
| Synthetic message stream deliveries verified | 47,489; contiguous offsets in both partitions |
| Repeated-delivery checks | 792 |
| RSS samples | 15,830, every 15 s |
| Process RSS | 34.8 MiB at start; 43.8–45.3 MiB after the first hour |

The run was requested for 72 hours (`--minutes 4320`). The operator stopped it
with SIGINT after about 66 hours to start the next qualification. The harness
writes its finish event and checkpoint only at the planned deadline, so neither
exists for this run. The event log and Raw files are complete up to the stop.
message stream remains simulated.

Next measurements should add a live message stream broker, several real sources running
together, a clean shutdown that writes the final checkpoint on an operator stop,
retained Raw fixtures for offline replay, and controlled network-failure
scenarios. The existing HTTP 429 branch ends that source's polling loop; the
observed timeout behavior must not be generalized to every HTTP error.

These results support an engineering qualification record. They do not establish
sector-specific regulatory compliance or certification.
