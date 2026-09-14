# SignFlow workflow

![SignFlow workflow](Workflow.png)

## Main path

1. The estimator provides an approved project brief.
2. The Strands intake agent uses Amazon Bedrock Nova Lite to produce typed sign rows.
3. The estimator reviews the editable schedule, resolves missing values, and approves any material substitutions.
4. The saved dimensions, quantities, and material choices feed the stock fit calculation.
5. The sheet engine considers permitted rotation, margins, and kerf, then uses genetic search and guillotine placement to produce layouts.
6. The estimator inspects the material plan and exports a CSV from the saved version.

## Conditional stock research

If a sign cannot fit standard stock, the user can request supplier research. Application code retrieves evidence and the Strands stock research agent filters relevant leads. The estimator confirms dimensions, material, thickness, and availability before using a stock option. Unresolved stock requirements remain unresolved.

This describes the currently implemented agent roles. Documentation for a different or additional agent version is pending clarification tomorrow.
