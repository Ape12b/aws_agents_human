# Architecture and trust boundaries

```mermaid
flowchart TD
    U[Estimator] -->|HTTPS + MFA| C[Cognito-authenticated ALB]
    C --> W[Next.js web container]
    W -->|private service discovery| A[FastAPI workflow container]
    A --> D[(DynamoDB projects)]
    A -->|IAM invocation| R[Bedrock AgentCore Runtime]
    R --> S[Strands intake agent]
    S --> B[Amazon Bedrock model]
    A -->|private service discovery| P[Production Manager container]
    A --> T[Deterministic calculators and catalogs]
```

The browser can reach only the authenticated web load balancer. The API and Production Manager have no public ingress rules. The API task role can access its project table and invoke only the deployed AgentCore runtime. AgentCore receives a separate execution role for ECR pull, Bedrock inference, logs, and traces.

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

