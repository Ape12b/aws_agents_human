# SignFlow — submission draft

Track: Professional Agents

## Short pitch
SignFlow turns an architectural-signage estimator's approved brief into an editable sign schedule and a reviewable material plan. It preserves human control over substitutions and release while handling repetitive data entry, stock matching and sheet-layout calculations.

## The problem
Small signage shops repeatedly translate project requirements into quantities, finished dimensions, panel materials and production notes. Mixed sign types make that work easy to get wrong: a material can leak from one row into another, a count can be copied incorrectly, or a long part can be rejected even though it fits when rotated. An estimator needs an inspectable working plan, not another paragraph of advice.

## What we built
The estimator provides an approved production brief. A Strands agent using Amazon Nova Lite extracts a draft schedule. The estimator can edit it directly, compare it with the original brief and choose materials by name. Material substitutions are highlighted and require explicit approval.

Material gauging runs separately after review. Deterministic code tests standard stock, permits approved rotation, accounts for margins and kerf, and generates navigable sheet layouts. A material summary shows sheet counts, placed panel blanks and area-weighted utilization. An exported CSV preserves the saved version and identifies excluded items.

If neither standard stock size fits, the user can invoke a specialized supplier-research path. It retrieves supplier leads and uses a Strands agent to assess relevance. Supplier dimensions and availability still require human confirmation; a web result is not purchase approval.

Project records, revisions, approvals and lifecycle actions persist. Archiving is reversible, while deletion requires the project name. Production inventory and load checks are simulated prototype features.

## How it works
AWS hosts the app behind Cognito authentication and an application load balancer. Next.js serves the interface, FastAPI manages workflows, DynamoDB persists projects, and Strands invokes Nova Lite. Rectangular nesting and catalog resolution run in code. AgentCore is deployed as an optional runtime; the current default intake path invokes Bedrock directly from the API.

## What we learned
The important reliability improvement was the extraction contract. Requiring every nullable field caused the model to repair missing values repeatedly. Allowing absent facts to stay missing, using source-text checks for unambiguous facts and resolving exact catalog matches in code improved the tested workflow substantially. A stronger model did not fix the underlying contract.

The nesting implementation also needed a deterministic baseline. A twenty-panel example initially required eight sheets; a uniform rotated arrangement required seven. The optimizer now includes those baselines and always prefers fewer sheets before offcut size.

## Evidence we can show
Two consecutive live Nova Lite evaluations passed all 61 checks across seven briefs. The 14 requests took 1.534–2.872 seconds. These are local-to-Bedrock extraction measurements, not complete deployed user-journey timings. Browser tests cover editing, conflict approval, layouts, export, mobile width and project lifecycle. See VERIFICATION.md for scope and limitations.

## Impact — estimator-reported baseline
Audience: architectural-signage estimators and small manufacturing shops.

The estimator reports that a brief like the 100 acrylic + 200 aluminum example takes about an hour: first create an Excel sheet, cross-check the values, re-enter the same data in a tool such as OptiCutter, then obtain sheet counts. This is the estimator’s experience, not an independently timed benchmark.

SignFlow brings those steps into one workflow: extract the schedule, review it, calculate layouts and export the material plan. Human review still takes time. The measured 1.5–2.9-second figure covers extraction only; it must not be presented as the complete reviewed takeoff time.

## Before submission
- Add the public repository URL. The MIT license selected by the project owner is now in LICENSE.
- Include the architecture diagram and setup instructions.
- Record the complete working journey within the five-minute limit.
- Confirm judge access to the live demo without exposing account credentials.
- Add the team's AWS Builder ID through the submission form.
- Verify every performance claim against the recorded build.

This is a local draft. Nothing has been published or submitted.
