# Architecture and trust boundaries

![SignFlow architecture](architecture.svg)

```mermaid
flowchart TD
    U[Estimator] -->|HTTPS + MFA| C[Cognito-authenticated ALB]
    C --> W[Next.js web container]
    W -->|private service discovery| A[FastAPI workflow container]
    A --> D[(DynamoDB projects)]
    A --> S[Strands extraction in API process]
    S --> B[Amazon Bedrock Nova Lite]
    A -. optional .-> R[AgentCore runtime]
    R -.-> B
    A -->|private service discovery| P[Production Manager container]
    A --> T[Deterministic calculators and catalogs]
```

The browser can reach only the authenticated web load balancer. The API and Production Manager have no public ingress rules. The API task role can access its project table, invoke the Nova Lite inference profile and its three model destinations, and invoke the optional deployed AgentCore runtime. Intake uses direct Bedrock inference to avoid per-request runtime startup. AgentCore receives a separate execution role for ECR pull, Bedrock inference, logs, and traces.

## Responsibility split

| Component | Answers |
|---|---|
| Human estimator | What do the drawings, specifications, code, and contract require? |
| Strands agent | What production facts did the estimator provide, and what is missing? |
| Deterministic tools | What sheet and linear stock allowances follow from those approved facts? |
| Project database | What is the current approved workflow state and audit history? |
| Production Manager | Can the simulated shop start, and what load or inventory risk exists? |

## Container model

All deployable application images are multi-stage, non-root images. AWS assets are built for `linux/arm64`. AgentCore exposes port `8080`, `GET /ping`, and `POST /invocations`; Fargate services use container health checks and rolling-deployment circuit breakers.


## Editable intake and explicit gauging

Intake persists extracted rows without planning. Version-checked sheet edits and material-change approvals precede explicit gauging. Standard stock selection and nesting are deterministic. A separate larger-stock research subagent runs only after server-side checks establish that neither standard sheet can fit the affected part. Supplier evidence is advisory and cannot approve stock. See [the workflow](EDITABLE_SHEET.md).
