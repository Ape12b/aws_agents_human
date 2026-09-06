#!/usr/bin/env node
import * as cdk from "aws-cdk-lib";
import { SignFlowStack } from "../lib/signflow-stack";

const app = new cdk.App();
new SignFlowStack(app, "SignFlowStack", {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION ?? "us-east-1",
  },
  description: "SignFlow container services, Cognito MFA, DynamoDB, and Bedrock AgentCore",
});
