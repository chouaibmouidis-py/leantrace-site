# Two cloud trials

Reviewed December 14, 2026. Times are UTC. Both trials used a cloud instance with 2 vCPU and 2 GiB RAM. The [engineering paper](https://leantrace.org/engineering.html)
presents the two workloads, their results and verification.

## 66-hour collection trial

From December 9 at 20:03:43 to December 12 at 14:01:09, the ingestion harness
ran in one process for 65 h 57 min before the operator stopped it. It collected
USGS, NOAA and NASA EONET responses every five minutes alongside a simulated
message flow.

| Measure | Result |
| --- | --- |
| HTTP responses verified | 792 per source |
| HTTP or transport errors | 0 recorded |
| Synthetic message stream deliveries verified | 47,489 across two partitions, contiguous positions |
| Repeated-delivery checks | 792 |
| Memory samples | 15,830, one every 15 seconds |
| Process RSS after the first hour | 43.8–45.3 MiB |

The HTTP checks compared received and stored byte counts and SHA-256 fingerprints.
Repeated identical message stream deliveries reused their existing Raw files. Stream messages
and consumer callbacks were simulated in this collection workload.

## December 13–14 pipeline trial

The application, message broker and public-stream producers ran on a cloud
instance with 2 vCPU and 2 GiB RAM. Fifteen sources were configured; twelve
produced Silver runs, and 22 business tables were published in Gold.

The source event window spans 35 h 12 min 36 s, from December 13 at 04:57:43
to December 14 at 16:10:19. Effective Gold publications span about 24 h 48 min,
from December 13 at 15:23:21 to December 14 at 16:11:32.

| Measure | Result |
| --- | --- |
| Raw extractions | 7,471 |
| Completed Silver runs | 7,469 |
| New Gold publications | 7,383 |
| Gold schedule checks already current | 10,816 |
| Published business tables | 22 |
| Latest NYC Taxi detailed Gold | 3,328,747 rows, 22 fields |
| NYC Taxi quarantined rows per Silver run | 146,479, retained with rejection reasons |

### Recovery

The service had a 960 MiB memory ceiling and swap disabled. Linux stopped its
process twice when that ceiling was reached. The configured restart policy
returned the application to service in 12 seconds and 13 seconds. Processing
and destination transfers resumed.

The first stop occurred on December 13 at 11:28:39, after NYC extraction and
before its first successful Silver. The second occurred on December 14 at
11:40:14, after NYC Silver completed at 11:38:23 and during the Gold/transfer
sequence. A destination operation succeeded at 11:40:37 and detailed NYC Gold
was published at 11:41:05 from that completed Silver run.

### Recorded operation outcomes

The source journal records 33 extraction failures: ten initial message stream failures
for each of Bluesky, RIPE and Wikimedia, plus one for each GHCN object storage source and
one for RNAcentral database. The three sources without Silver account for
2,871 repeated summary-publication failures; NYC summary recorded 95 failures
before successful publication.

The destination journal records 7,074 successful operations and six failed
transfers: one before its Gold table existed and five before the service received
its cloud token. Later transfers succeeded.

### Final integrity checks

After the services stopped, verification checked the stored cloud data against
its metadata and manifests. It compared fingerprints, sizes and declared
dataset row counts, and followed Raw → Silver → Gold provenance.

| Check | Result |
| --- | --- |
| Raw data files | 7,471 verified |
| Silver accepted, rejected and reason files | 7,469 of each verified |
| Raw → Silver fingerprint links | 7,469 verified |
| Gold data and Silver source links | 7,383 verified |
| Current Gold pointers | 22 verified |
| Distinct files hashed, including source manifests | 41,533 |
| Integrity errors | 0 |
| Verification duration | 244.34 seconds |

The inventory covers files referenced by retained metadata and manifests. The
EC2 instance was stopped after the evidence and verification results were collected.

## Resource management

Controlled Gold scans and capacity-managed transfers are described in the
[current workflow](https://leantrace.org/engineering.html#resource-management).
The public sandbox remains a runnable synthetic data-quality exercise; its
[test toolkit](https://github.com/chouaibmouidis-py/leantrace-sandbox/blob/main/docs/testing.md) explains the checks available in this repository.
