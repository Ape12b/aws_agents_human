# SignFlow AgentCore runtime

This image contains only the Strands intake agent and its controlled planning tools. It follows
the Amazon Bedrock AgentCore Runtime HTTP contract:

- `GET /ping`
- `POST /invocations`
- port `8080`
- Linux ARM64 image

Example invocation payload:

```json
{
  "source_summary": "Estimator-approved summary for 24 interior flat-panel room signs...",
  "current_specification": null,
  "clarification": null
}
```

Build from the repository root:

```bash
docker buildx build --platform linux/arm64 -f agent_runtime/Dockerfile -t signflow-agent:arm64 .
```

