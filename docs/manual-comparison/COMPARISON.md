# Manual workflow and SignFlow comparison

## Recording review
The supplied Process_recording.mp4 is 1,226.766633 seconds (20:26.77), 1918 x 996 pixels. Timestamped samples show source-to-Excel transcription and checking through about 12 minutes, then spreadsheet-to-OptiCutter re-entry and calculations through the end. This is a strong visual demonstration of repeated entry. The 15-second montage is labeled 81.8x speed; the SignFlow footage is real-time and silent, ready for voiceover.

## Matched SignFlow capture
The same 20-item package preserves 211 panels and seven distinct catalog materials. The local app calls real Bedrock Nova Lite using Strands. It uses the new large-brief batching fix, not yet deployed to AWS. A monolithic preflight timed out; the fixed preflight and recorded run both preserved all 20 rows.

Recorded intake: 6.722 seconds. Recorded gauge action: 1.871 seconds. Submit-to-CSV workflow, including scripted checks, scrolling, a material-conflict demonstration and presentation pauses: 38.995 seconds. The separate preflight took 27.608 seconds at the client, with 6.239 seconds logged inside the API; neither should be substituted for the recorded run. The result is 24 stock sheets with the app's default stock selection, 0.25-inch margins and 0.125-inch kerf.

These are observations from one manual recording and one automated demonstration, not a controlled human productivity study. Scripted checks are not a timed estimator review. Do not claim a percentage reduction in complete professional review time. A defensible line is: “My manual recording took about 21 minutes. This automated SignFlow demonstration produced the schedule and exported a material plan in 39 seconds, with estimator review still required.”

## Light OptiCutter cross-check
The comparison reruns the actual exported part batches through SignFlow's nesting function, using each export's stock dimensions. Zero allowances reproduce the edge-to-edge, touching geometry shown in these exports; kerf settings are not separately declared in the CSV. All five required-sheet counts match under those conditions. This is a calculation comparison, not approval to mix different materials.

| Export | Exported batch | OptiCutter | SignFlow, same stock / zero allowances | SignFlow, same stock / default allowances |
|---|---|---:|---:|---:|
| (5) | 15 aluminum-composite panels, 60 x 120 | 3 | 3 | 3 |
| (6) | 20 clear-acrylic panels, reception omitted, 48 x 96 | 3 | 3 | 3 |
| (7) | 12 PVC panels, 48 x 96 | 2 | 2 | 3 |
| (8) | 114 panels: non-glare group plus clear reception panels, 48 x 96 | 3 | 3 | 3 |
| (9) | 6 panels: stainless plaques plus polycarbonate equipment signs, 48 x 96 | 1 | 1 | 1 |

Sources: supplied optiCutter2d (5).csv through optiCutter2d (9).csv in Downloads. Repetitions and individual placements were counted, not merely the stock summary.

## Why the complete plan is different
- The five supplied exports cover 167 panels. The 44-panel aluminum group has no supplied export; that does not establish whether it was calculated in the recording.
- Export (8) includes eight reception signs, which the source brief specifies as clear acrylic, together with non-glare acrylic. SignFlow keeps those materials separate.
- Export (9) combines two stainless-steel plaques with four polycarbonate signs. SignFlow uses separate stock for them.
- Export (5) uses 60 x 120 stock for the entire ACM group. SignFlow currently selects 48 x 96 stock whenever each individual item fits, reserving 60 x 120 for the feature panel. That policy can use more sheets and more purchased area than optimizing across both sizes together. It is not an optimizer equivalence claim.
- PVC export (7) nests edge-to-edge. SignFlow reserves cutting margins and kerf, giving three sheets for this batch.

## Recorded app totals
| Material | Stock | Panels | Sheets |
|---|---|---:|---:|
| ACRYLIC-NG-125-48X96 | 48 x 96 in | 106 | 3 |
| ACRYLIC-CLEAR-125-48X96 | 48 x 96 in | 28 | 4 |
| ALUMINUM-125 | 48 x 96 in | 44 | 7 |
| PVC-125 | 48 x 96 in | 12 | 3 |
| ACM-125 | 48 x 96 in | 14 | 4 |
| POLYCARBONATE-125 | 48 x 96 in | 4 | 1 |
| STAINLESS-125 | 48 x 96 in | 2 | 1 |
| ACM-125 | 60 x 120 in | 1 | 1 |

All 211 recorded placements were checked for exact item quantity, original dimensions (rotation allowed), stock bounds and non-overlap. Seventy-one backend tests passed after the batching and timeout changes; the additional context-preservation test also passed (21 extraction-resilience tests).

## Video assets
- signflow-before-after.mp4: labeled 15-second manual montage, unsped SignFlow capture, short comparison card.
- signflow-20-demo.mp4: app capture alone.
- manual-montage-15s.mp4: manual segment alone.
- signflow-20-uncut.webm: raw app recording.

No existing production project was used or changed. Temporary rehearsal projects are removed after the run.
