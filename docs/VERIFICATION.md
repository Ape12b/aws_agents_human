# Hackathon verification — September 13, 2026

## Live extraction
Model: us.amazon.nova-lite-v1:0 through Strands, called from the local test environment with real AWS credentials. These are inference measurements, not signed-in deployed browser timings.

Two consecutive runs of the seven-brief evaluation passed 61/61 checks each. Across the 14 requests, elapsed time was 1.534–2.872 seconds. The cases cover flat panels, sign boxes, acrylic letters, thermoformed faces, miscellaneous work, a mixed two-row schedule and unlisted brass. Checks include exact item count, selected production facts and several facts that must remain absent. This is a small regression suite, not a general accuracy guarantee.

Earlier runs exposed required-null repair loops, omitted letter counts and thickness, missing catalog matches, and some invented fields. The final extraction contract permits absent nullable fields, limits model/network retries, and uses narrowly scoped literal-source checks and exact catalog resolution. Nova Pro was evaluated and was not selected. No new model permissions were added.

Reproduce in a configured backend environment:
```
BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0 python -m evals.run_intake_evals
```
Any failed expected field or item count fails the run. Live inference incurs AWS usage charges.

## Calculation regression
Twenty 30 x 40-inch aluminum blanks on 48 x 96-inch stock now require seven sheets instead of the previous eight. The optimizer includes uniform-rotation baselines, keeps strong candidates between generations and prioritizes sheet count over offcut size. This is a verified example, not a general material-savings percentage or proof of global optimality.

## Browser checks
Local browser regressions cover intake/edit/save, material conflict approval, gauging, weighted multi-material summary, sheet navigation, CSV export, stale-result gating, mobile page width, archive, restore and confirmed deletion. Local extraction is rule-based; these browser checks do not establish live model accuracy.

## Recorded rehearsal
The local interface completed the two-row, 300-sign fictional Riverside Clinic workflow using real Bedrock inference. The recording shows material-conflict detection, saving, gauging, layout navigation and CSV export. Its material plan contains 53 stock sheets. The disposable rehearsal project was removed afterward. See [the rehearsal video](signflow-live-rehearsal.webm).

## Deployed API verification
The updated AWS API (task revision 7) passed a disposable three-row production workflow: real Bedrock intake and exact material resolution, gauging across both standard stock sizes, the seven-sheet rotation regression, saved-plan invalidation, archive and restore. The intake request took 4.735 seconds from a temporary Fargate verification task. This includes the deployed API and inference, but excludes browser authentication and human review. The task exited with code 0 and confirmed deletion of its exact synthetic project.

## Final rollout
CloudFormation completed both updates successfully. API revision 7 and web revision 8 each reached COMPLETED with one running task and no pending tasks; the final web load-balancer target is healthy. Public HTTPS returned the expected Cognito sign-in redirect. The final web image includes the independently tested per-layout stock-dimension label correction.

Backend verification: 68 tests passed. Frontend TypeScript and production build passed, along with the sheet workflow, material-plan and project-management browser regressions.

## Outstanding production evidence
Repeat the complete signed-in browser workflow on AWS after the final frontend rollout. Browser automation could not access the signed-in session because of a local sandbox failure. Capture actual end-to-end timing and record the narrated final demo. MIT licensing and architecture assets are prepared; public repository publication and submission remain outstanding.
