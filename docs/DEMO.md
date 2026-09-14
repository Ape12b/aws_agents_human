# Agents for Humans demo

Track: Professional Agents. Video limit: five minutes.

## Before recording
Sign in to the AWS deployment and rehearse the exact brief below. Localhost uses the local rule-based extractor and is not evidence of a live AI run. Keep a recorded backup of a successful real run. Do not imply a recording is live.

## 0:00–0:35 — A specific professional problem
Explain how an architectural signage estimator repeatedly transfers quantities, dimensions, materials and fabrication details from an approved brief into a production schedule and material takeoff. State that contractual and code review has already happened. Use the estimator-reported baseline: about an hour to create an Excel sheet, cross-check values, re-enter the same data in OptiCutter, and obtain sheet counts. Attribute this to the estimator’s experience. Contrast the steps with the actual demonstrated SignFlow workflow; do not equate model latency with total reviewed takeoff time.

## 0:35–1:35 — Brief to editable schedule
Use the default two-item brief: 100 acrylic room-identification signs and 200 aluminum wayfinding signs. Submit on AWS. Show the real wait, concise sign names, preserved quantities, inch dimensions and catalog material dropdown. Explain that Strands with Nova Lite performs extraction; calculations run in tested code. Open the original brief for comparison.

## 1:35–2:20 — A meaningful human decision
Temporarily select acrylic for the aluminum row. Show the conflict. Restore aluminum, save, and gauge. Explain that approval is necessary for a substitution, not for every arithmetic step. Avoid implying that choosing an alternate material is engineering approval.

## 2:20–3:25 — A usable material result
Show sheet count, panel-blank count and area-weighted utilization. Navigate the stock layouts. Point out that a 60-by-10-inch part can rotate onto a 48-by-96-inch sheet. Show stock margins and kerf. Download the CSV material plan to demonstrate a handoff. Utilization is not a claimed cost saving.

## 3:25–4:10 — Exception handling (optional)
Use a prepared, clearly identified oversized aluminum example. Both standard sizes must fail before supplier research is available. Show the supplier lead, its evidence and the requirement to confirm dimensions and availability. If a supplier site is unavailable, explain that limitation rather than concealing it.

## 4:10–4:45 — Trust and architecture
Show the architecture diagram: Cognito/ALB, Next.js, FastAPI, Strands/Nova Lite, DynamoDB and deterministic planning. AgentCore is supported but is not the active default extraction path. Production inventory/load assessment is simulated. Archive/restore are optional product-lifecycle proof, not the main story.

## 4:45–5:00 — Close
SignFlow turns an approved sign brief into a reviewable material plan, while keeping material substitutions and release under human control. Identify the audience as small architectural-signage shops. Describe future validation without presenting it as completed work.

## Rehearsal assets

[Watch the local rehearsal](signflow-live-rehearsal.webm) and inspect the [sample material-plan CSV](sample-material-plan.csv). The rehearsal uses a fictional Riverside Clinic brief, the local interface and real Bedrock inference. It demonstrates extraction, a material conflict, saving, gauging, sheet navigation and export. It is not a signed-in production recording or an independently timed estimator comparison.
