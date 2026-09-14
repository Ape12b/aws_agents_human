# Short demo storyboard

Use the same fictional 20-item brief for the manual workflow and SignFlow recording. It contains 211 individual panels, seven catalog materials and 20 separate line items. The 60 x 10-inch aluminum row exercises rotation. The 55 x 110-inch aluminum-composite row requires the 60 x 120-inch planning stock size with the configured margins. This new brief has not yet been run through live extraction; rehearse it and check all 20 rows before recording.

## 0:00–0:15 — Manual workflow montage
Show the source brief, manual spreadsheet entry, cross-checking, entry into the cutting tool and the resulting sheet counts. Keep a readable “Manual workflow · footage sped up” label. Do not present the sample spreadsheet as real footage of manual work unless it was actually entered manually.

Voiceover: “An estimator turns this brief into a spreadsheet, checks every quantity and dimension, then enters it again in a cutting tool. In my experience, even a smaller package can take about an hour.”

## 0:15–0:56 — SignFlow
Record this same brief: paste, extract, compare key rows against the source, show a material conflict, restore the requested material, save, gauge, inspect layouts and export. Preserve enough screen time for one human decision and the result to be legible. Clearly label any accelerated or edited sections. Do not force an unseen 20-row review into a claimed 41-second completion time. The existing 41-second, two-item rehearsal can be a close-up illustration, but is not a matched before/after comparison.

Voiceover: “SignFlow extracts an editable schedule. I review the facts and resolve material conflicts. It then calculates stock layouts and exports a material plan, without making me enter the same schedule twice.”

## 0:56–1:26 — Architecture
Show docs/architecture.png. Reveal or highlight the path as you speak; avoid reading every service name.

Voiceover: “SignFlow uses a Next.js workspace and a FastAPI service on AWS Fargate. A Strands agent calls Amazon Bedrock Nova Lite to extract the brief. Tested code handles catalog matching and stock layouts, while DynamoDB stores project versions. Cognito controls access. If standard stock cannot fit a panel, a separate research agent can look for larger stock. People review substitutions and supplier leads before acting.”

AgentCore is supported but is not the active extraction path. The production-load service is simulated. The example's 5 x 10-foot stock is a planning option, not a verified supplier inventory claim.

## Optional final 5–10 seconds
Hold the final material plan and a readable app URL. Close: “One brief. One reviewed schedule. A material plan you can hand off.”

Use the estimator-reported hour as an attributed baseline. Measure a complete reviewed session before claiming a specific time saved. The existing 4.735-second production result is intake latency for a different three-row test, not a 20-row benchmark or total takeoff time.
