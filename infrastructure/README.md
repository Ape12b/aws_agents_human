# SignFlow AWS deployment

This CDK stack builds and deploys all application components as ARM64 containers:

- Next.js web service on ECS Fargate behind an HTTPS Application Load Balancer
- FastAPI application service on ECS Fargate, reachable only from the web service
- Production Manager simulator on ECS Fargate, reachable only from the API
- Strands extraction using Nova Lite directly from the API, plus an optional AgentCore runtime
- DynamoDB project storage with point-in-time recovery
- Cognito hosted login with mandatory authenticator-app MFA

The Fargate tasks use public subnets with public IPs to avoid a NAT Gateway charge. Their security groups expose no application port to the internet; the ALB is the only public ingress path.

## Prerequisites

- AWS CDK bootstrap completed in the target account and region
- an ACM certificate in the target region
- a DNS hostname you can point at the emitted load balancer DNS name
- Bedrock model access for the configured model or inference profile

## Validate and deploy

```bash
npm ci
npm test
npx cdk deploy \
  --parameters CertificateArn=arn:aws:acm:REGION:ACCOUNT:certificate/ID \
  --parameters ApplicationDomain=signflow.example.com
```

After deployment, create estimator users in the emitted Cognito user pool and map the application hostname to `LoadBalancerDnsName` in DNS.


### Intake latency fix

The API now sets `ANALYZER_MODE=bedrock` and uses `us.amazon.nova-lite-v1:0` directly.
Its IAM inference permissions are limited to that profile and its three Nova Lite model
ARNs. `BedrockModelId` configures the optional AgentCore runtime, whose permissions are also restricted to Nova Lite. Changing either model requires updating its environment and matching IAM resources.
Extraction has no production tools; the backend computes the canonical plan afterward.
CloudWatch API logs include `intake_model` elapsed time/cycles/tokens and `api_request`
elapsed time. The optional AgentCore path also logs `intake_runtime` duration.

Redeploy the existing stack from this directory using `npx cdk deploy SignFlowStack --profile signflow`.
Verify a new intake and clarification on the authenticated site after the rollout.
The opt-in `python -m evals.live_intake_smoke` from `backend` checks the regression
against real Bedrock credentials and incurs inference charges. It does not write projects.
