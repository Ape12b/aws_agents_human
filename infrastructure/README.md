# SignFlow AWS deployment

This CDK stack builds and deploys all application components as ARM64 containers:

- Next.js web service on ECS Fargate behind an HTTPS Application Load Balancer
- FastAPI application service on ECS Fargate, reachable only from the web service
- Production Manager simulator on ECS Fargate, reachable only from the API
- Strands intake agent on Amazon Bedrock AgentCore Runtime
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
