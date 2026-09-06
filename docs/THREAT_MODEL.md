# Focused threat model

## Protected assets

- customer and project production information
- estimator approvals and audit history
- Bedrock and AgentCore invocation authority
- BOM, routing, and production-release state

## Principal risks and controls

| Risk | Control |
|---|---|
| Unauthenticated access | Cognito authorization-code flow enforced by the HTTPS ALB; MFA is required. |
| Weak transport or missing request evidence | TLS 1.2/1.3 policy, HTTP redirect, and retained ALB access logs with 90-day object expiry. |
| Direct API bypass | API and Production Manager security groups allow ingress only from their upstream container service. |
| AI invents contractual facts | Strict extraction prompt, nullable schema, missing-field validation, provenance, and no document-ingestion path. |
| AI approves or releases work | State-machine transitions permit approval and release only through human actions. |
| Concurrent overwrite | DynamoDB conditional writes compare the prior project version and return a conflict. |
| Over-privileged containers | Separate ECS and AgentCore IAM roles, non-root images, and read-only API/Production Manager filesystems. |
| Destructive stack removal | DynamoDB uses `RETAIN` and point-in-time recovery; the ALB has deletion protection. |
| Misleading schedule prediction | Production estimates identify the transparent rules version and expose inputs, risks, and blockers. |

## Residual risks before production use

- Configure organization-specific retention, backup, incident response, and log redaction.
- Add WAF rate limiting and security-managed rules to the ALB.
- Verify the Cognito/ALB token identity into audit actor IDs instead of the current demo actor label.
- Scope Bedrock model permissions to the selected foundation model or inference profile after the target account is known.
- Complete accessibility, structural, privacy, and contractual review with qualified humans.
