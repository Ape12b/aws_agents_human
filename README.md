# SignFlow

SignFlow is a human-reviewed production-planning application for small architectural signage manufacturers. An estimator supplies an approved plain-language brief after reviewing the contractual drawings and specifications. A Strands agent structures that brief, deterministic tools calculate materials and routing, and a human must approve the result before release.

## Safety boundary

SignFlow does not interpret contract drawings, certify code or accessibility compliance, make structural decisions, or approve work. Values remain visibly classified as provided, calculated, suggested, or missing. Approval and release are explicit human-only state transitions recorded in the project audit trail.

## Architecture

- Next.js estimator workspace
- FastAPI workflow and deterministic planning service
- Strands extraction calling Amazon Bedrock directly from the API; optional AgentCore runtime
- DynamoDB in AWS; SQLite for local container development
- separate Production Manager API for ETA, load, and shortage simulation
- Cognito hosted authentication with mandatory authenticator-app MFA
- ARM64 ECS Fargate containers behind an authenticated HTTPS load balancer

See [the architecture notes](docs/ARCHITECTURE.md), [demo script](docs/DEMO.md), and [AWS deployment guide](infrastructure/README.md).

## Run locally

```bash
docker compose up --build
```

Open `http://localhost:3000`. The web container proxies API calls over the Compose network. Local Compose uses a cost-free rule-based intake extractor so the complete demo works without AWS credentials. Set `ANALYZER_MODE=bedrock` and `BEDROCK_MODEL_ID=us.amazon.nova-lite-v1:0` to exercise Strands with Bedrock. AWS intake uses this direct path to avoid creating an AgentCore execution environment per request.

```bash
docker compose --profile test run --build --rm test
docker compose --profile test run --build --rm production-test
```

The isolated AgentCore production artifact is built explicitly for ARM64:

```bash
docker compose --profile agentcore build agent-runtime
```

With AWS credentials and Bedrock model access configured, run the seven-case intake evaluation from the backend environment:

```bash
cd backend
python -m evals.run_intake_evals
```

It reports field-level checks, mismatches and elapsed time; any incorrect required field fails the evaluation. It is intentionally separate from CI because each run performs live model inference.

## Deploy to AWS

The CDK stack requires an ACM certificate ARN and the application hostname that will point to the emitted ALB DNS name.

```bash
cd infrastructure
npm ci
npm test
npx cdk deploy \
  --parameters CertificateArn=arn:aws:acm:REGION:ACCOUNT:certificate/ID \
  --parameters ApplicationDomain=signflow.example.com
```

## What is intentionally deferred

- architectural drawing and advanced PDF interpretation
- computer vision and contract-document conclusions
- non-rectangular nesting, globally optimal packing and reusable-remnant inventory
- structural mounting engineering
- purchasing, ERP, and live shop-scheduling integrations

## Editable-sheet workflow

Descriptions now create an editable draft sheet before calculation. Save the reviewed dimensions, quantities and material selections, then run material gauging explicitly. See [the workflow and stock-research notes](docs/EDITABLE_SHEET.md).

## License

[MIT](LICENSE).

## Submission resources

The [architecture diagram](docs/SignFlowArchitecture.png) and [workflow diagram](docs/blog/Workflow.png) show the implemented application flow. The [blog draft](docs/blog/BuilderDraft.md) explains the motivation, agent roles, and comparison scope.

The temporary reviewer deployment uses a separate Cognito pool and project table. Its access deadline is enforced by both application services and scheduled account disablement. Credentials are supplied privately and are never committed. See [the verification record](docs/blog/DemoAccessPlan.md).

CI runs on both main and master, scans Git history for secrets, tests the services, and builds the frontend and infrastructure. Local credentials, recordings, presentation exports, and generated infrastructure output are excluded from new commits.
