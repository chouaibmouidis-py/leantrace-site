# Published walkthrough — business model to BI

Published video: https://youtu.be/WBc_L89uNyo

The completed English walkthrough runs for approximately 2 minutes 59 seconds. It uses actual LeanTrace and Tableau captures with a synthetic enterprise sales and logistics dataset.

## Recorded sequence

1. Introduce the business workflow and the model in LeanTrace.
2. Show facts, dimensions, their keys and relationships: 4 facts, 9 dimensions, 23 relationships.
3. Show the saved automatic Gold publication schedule, with a 60-second interval.
4. Present the final model and business results in Tableau: 24,822 order lines, 28,009 shipment lines, 87,027 stock movements and 570,000 daily inventory records.
5. Inspect the displayed order-line count, Gold publication ID and complete Gold file SHA-256 in Tableau.
6. Finish with a visible and spoken invitation to learn more at leantrace.org.

Narration uses Samantha at the same system default rate as the earlier workflow video. English captions accompany the recording. Captures exclude the Mac system menu, Dock, personal names and credentials.

## Evidence and accompanying guide

The displayed groups matched independent destination queries. Dimension keys and relationships passed uniqueness and orphan checks. The displayed Gold file fingerprint matched its actual bytes, manifest and destination publication record.

The website and illustrated guide additionally show four joined sales, their customer and product records, and the three distinct Gold file fingerprints. This additional screenshot is separate from the published video's count-based trace view. File fingerprints are shared by records from the same published file.

Publication stays automatic and independent of destination transfers and BI access. Public connection wording uses cloud destinations or a local Linux server.
