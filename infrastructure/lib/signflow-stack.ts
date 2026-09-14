import * as path from "node:path";
import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as agentcore from "aws-cdk-lib/aws-bedrockagentcore";
import * as cognito from "aws-cdk-lib/aws-cognito";
import * as dynamodb from "aws-cdk-lib/aws-dynamodb";
import * as ec2 from "aws-cdk-lib/aws-ec2";
import * as ecs from "aws-cdk-lib/aws-ecs";
import * as elbv2 from "aws-cdk-lib/aws-elasticloadbalancingv2";
import * as iam from "aws-cdk-lib/aws-iam";
import * as logs from "aws-cdk-lib/aws-logs";
import * as ecrassets from "aws-cdk-lib/aws-ecr-assets";
import * as servicediscovery from "aws-cdk-lib/aws-servicediscovery";
import * as s3 from "aws-cdk-lib/aws-s3";

export class SignFlowStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    const certificateArn = new cdk.CfnParameter(this, "CertificateArn", {
      type: "String",
      description: "ACM certificate ARN for the SignFlow HTTPS hostname",
    });
    const applicationDomain = new cdk.CfnParameter(this, "ApplicationDomain", {
      type: "String",
      description: "HTTPS hostname mapped to the load balancer, for example signflow.example.com",
    });
    const bedrockModelId = new cdk.CfnParameter(this, "BedrockModelId", {
      type: "String",
      default: "us.amazon.nova-lite-v1:0",
      description: "Bedrock model or inference-profile ID used by the Strands intake agent",
    });

    const repositoryRoot = path.join(__dirname, "..", "..");
    const platform = ecrassets.Platform.LINUX_ARM64;
    const apiImage = new ecrassets.DockerImageAsset(this, "ApiImage", {
      directory: path.join(repositoryRoot, "backend"),
      platform,
    });
    const productionImage = new ecrassets.DockerImageAsset(this, "ProductionManagerImage", {
      directory: path.join(repositoryRoot, "production_manager"),
      platform,
    });
    const webImage = new ecrassets.DockerImageAsset(this, "WebImage", {
      directory: path.join(repositoryRoot, "frontend"),
      platform,
    });
    const agentImage = new ecrassets.DockerImageAsset(this, "AgentRuntimeImage", {
      directory: repositoryRoot,
      file: "agent_runtime/Dockerfile",
      platform,
    });

    const projects = new dynamodb.Table(this, "Projects", {
      partitionKey: { name: "project_id", type: dynamodb.AttributeType.STRING },
      billingMode: dynamodb.BillingMode.PAY_PER_REQUEST,
      encryption: dynamodb.TableEncryption.AWS_MANAGED,
      pointInTimeRecoverySpecification: { pointInTimeRecoveryEnabled: true },
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    projects.addGlobalSecondaryIndex({
      indexName: "status-updated-index",
      partitionKey: { name: "status", type: dynamodb.AttributeType.STRING },
      sortKey: { name: "updated_at", type: dynamodb.AttributeType.STRING },
      projectionType: dynamodb.ProjectionType.ALL,
    });

    const agentRole = new iam.Role(this, "BedrockAgentCoreExecutionRole", {
      assumedBy: new iam.ServicePrincipal("bedrock-agentcore.amazonaws.com", {
        conditions: {
          StringEquals: { "aws:SourceAccount": this.account },
          ArnLike: {
            "aws:SourceArn": `arn:${this.partition}:bedrock-agentcore:${this.region}:${this.account}:runtime/signflow_intake-*`,
          },
        },
      }),
    });
    const agentImagePullGrant = agentImage.repository.grantPull(agentRole);
    agentRole.addToPolicy(new iam.PolicyStatement({
      actions: ["ecr:GetAuthorizationToken"],
      resources: ["*"],
    }));
    agentRole.addToPolicy(new iam.PolicyStatement({
      actions: ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      resources: [
        `arn:${this.partition}:bedrock:${this.region}:${this.account}:inference-profile/us.amazon.nova-lite-v1:0`,
        ...["us-east-1", "us-east-2", "us-west-2"].map(region =>
          `arn:${this.partition}:bedrock:${region}::foundation-model/amazon.nova-lite-v1:0`),
      ],
    }));
    agentRole.addToPolicy(new iam.PolicyStatement({
      actions: [
        "logs:CreateLogGroup",
        "logs:CreateLogStream",
        "logs:DescribeLogStreams",
        "logs:PutLogEvents",
        "xray:PutTraceSegments",
        "xray:PutTelemetryRecords",
      ],
      resources: ["*"],
    }));

    const runtime = new agentcore.CfnRuntime(this, "IntakeAgentRuntime", {
      agentRuntimeName: "signflow_intake",
      description: "Structures human-approved signage briefs for deterministic planning",
      roleArn: agentRole.roleArn,
      agentRuntimeArtifact: {
        containerConfiguration: { containerUri: agentImage.imageUri },
      },
      networkConfiguration: { networkMode: "PUBLIC" },
      environmentVariables: {
        AWS_REGION: this.region,
        BEDROCK_MODEL_ID: bedrockModelId.valueAsString,
      },
      lifecycleConfiguration: {
        idleRuntimeSessionTimeout: 300,
        maxLifetime: 1800,
      },
      protocolConfiguration: "HTTP",
    });
    agentImagePullGrant.applyBefore(runtime);

    const vpc = new ec2.Vpc(this, "Vpc", {
      maxAzs: 2,
      natGateways: 0,
      subnetConfiguration: [
        { name: "containers", subnetType: ec2.SubnetType.PUBLIC, cidrMask: 24 },
      ],
    });
    const cluster = new ecs.Cluster(this, "Cluster", {
      vpc,
      containerInsightsV2: ecs.ContainerInsights.ENABLED,
      defaultCloudMapNamespace: { name: "signflow.local" },
    });

    const runtimePlatform: ecs.RuntimePlatform = {
      cpuArchitecture: ecs.CpuArchitecture.ARM64,
      operatingSystemFamily: ecs.OperatingSystemFamily.LINUX,
    };
    const logGroup = (name: string) => new logs.LogGroup(this, `${name}Logs`, {
      retention: logs.RetentionDays.ONE_WEEK,
      removalPolicy:
        name === "Web"
          ? cdk.RemovalPolicy.RETAIN
          : cdk.RemovalPolicy.DESTROY,
    });

    const productionTask = new ecs.FargateTaskDefinition(this, "ProductionTask", {
      cpu: 256,
      memoryLimitMiB: 512,
      runtimePlatform,
    });
    productionTask.addContainer("production-manager", {
      image: ecs.ContainerImage.fromDockerImageAsset(productionImage),
      logging: ecs.LogDrivers.awsLogs({ logGroup: logGroup("ProductionManager"), streamPrefix: "app" }),
      readonlyRootFilesystem: true,
      healthCheck: {
        command: ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')\""],
      },
      portMappings: [{ containerPort: 8080, name: "http" }],
    });
    const productionService = new ecs.FargateService(this, "ProductionService", {
      cluster,
      taskDefinition: productionTask,
      desiredCount: 1,
      assignPublicIp: true,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
      cloudMapOptions: { name: "production-manager", dnsRecordType: servicediscovery.DnsRecordType.A },
      healthCheckGracePeriod: cdk.Duration.seconds(30),
      circuitBreaker: { rollback: true },
      minHealthyPercent: 100,
      maxHealthyPercent: 200,
    });

    const apiTask = new ecs.FargateTaskDefinition(this, "ApiTask", {
      cpu: 512,
      memoryLimitMiB: 1024,
      runtimePlatform,
    });
    projects.grantReadWriteData(apiTask.taskRole);
    // Direct extraction avoids starting a new AgentCore session per short request.
    // Limit access to the verified Nova Lite profile and its three model destinations.
    apiTask.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"],
      resources: [
        `arn:${this.partition}:bedrock:${this.region}:${this.account}:inference-profile/us.amazon.nova-lite-v1:0`,
        ...["us-east-1", "us-east-2", "us-west-2"].map(region =>
          `arn:${this.partition}:bedrock:${region}::foundation-model/amazon.nova-lite-v1:0`),
      ],
    }));
    apiTask.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ["bedrock-agentcore:InvokeAgentRuntime"],
      resources: [
        runtime.attrAgentRuntimeArn,
        `${runtime.attrAgentRuntimeArn}/runtime-endpoint/DEFAULT`,
      ],
    }));
    apiTask.addContainer("api", {
      image: ecs.ContainerImage.fromDockerImageAsset(apiImage),
      logging: ecs.LogDrivers.awsLogs({ logGroup: logGroup("Api"), streamPrefix: "app" }),
      readonlyRootFilesystem: true,
      environment: {
        APP_ENV: "production",
        AWS_REGION: this.region,
        DATABASE_BACKEND: "dynamodb",
        DYNAMODB_TABLE: projects.tableName,
        AGENT_RUNTIME_ARN: runtime.attrAgentRuntimeArn,
        ANALYZER_MODE: "bedrock",
        BEDROCK_MODEL_ID: "us.amazon.nova-lite-v1:0",
        PRODUCTION_MANAGER_URL: "http://production-manager.signflow.local:8080",
      },
      healthCheck: {
        command: ["CMD-SHELL", "python -c \"import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')\""],
      },
      portMappings: [{ containerPort: 8080, name: "http" }],
    });
    const apiService = new ecs.FargateService(this, "ApiService", {
      cluster,
      taskDefinition: apiTask,
      desiredCount: 1,
      assignPublicIp: true,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
      cloudMapOptions: { name: "api", dnsRecordType: servicediscovery.DnsRecordType.A },
      healthCheckGracePeriod: cdk.Duration.seconds(60),
      circuitBreaker: { rollback: true },
      minHealthyPercent: 100,
      maxHealthyPercent: 200,
    });
    productionService.connections.allowFrom(apiService, ec2.Port.tcp(8080), "API to production manager");
    const apiScaling = apiService.autoScaleTaskCount({ minCapacity: 1, maxCapacity: 3 });
    apiScaling.scaleOnCpuUtilization("ApiCpuScaling", { targetUtilizationPercent: 65 });

    const webTask = new ecs.FargateTaskDefinition(this, "WebTask", {
      cpu: 256,
      memoryLimitMiB: 512,
      runtimePlatform,
    });
    webTask.addContainer("web", {
      image: ecs.ContainerImage.fromDockerImageAsset(webImage),
      logging: ecs.LogDrivers.awsLogs({ logGroup: logGroup("Web"), streamPrefix: "app" }),
      environment: {
        API_INTERNAL_URL: "http://api.signflow.local:8080",
        HOSTNAME: "0.0.0.0",
        PORT: "3000",
      },
      healthCheck: {
        command: [
          "CMD-SHELL",
          "wget -S -T 3 -O /dev/null http://127.0.0.1:3000/ >> /proc/1/fd/1 2>&1 || exit 1",
        ],
        interval: cdk.Duration.seconds(30),
        timeout: cdk.Duration.seconds(5),
        retries: 3,
        startPeriod: cdk.Duration.seconds(60),
      },
      portMappings: [{ containerPort: 3000, name: "http" }],
    });
    const webService = new ecs.FargateService(this, "WebService", {
      cluster,
      taskDefinition: webTask,
      desiredCount: 1,
      assignPublicIp: true,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
      healthCheckGracePeriod: cdk.Duration.seconds(60),
      circuitBreaker: { rollback: true },
      minHealthyPercent: 100,
      maxHealthyPercent: 200,
    });
    apiService.connections.allowFrom(webService, ec2.Port.tcp(8080), "Web proxy to private API");
    const webScaling = webService.autoScaleTaskCount({ minCapacity: 1, maxCapacity: 3 });
    webScaling.scaleOnCpuUtilization("WebCpuScaling", { targetUtilizationPercent: 65 });

    const userPool = new cognito.UserPool(this, "Users", {
      selfSignUpEnabled: false,
      signInAliases: { email: true },
      mfa: cognito.Mfa.REQUIRED,
      mfaSecondFactor: { sms: false, otp: true },
      accountRecovery: cognito.AccountRecovery.EMAIL_ONLY,
      passwordPolicy: { minLength: 12, requireDigits: true, requireLowercase: true, requireUppercase: true },
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    const userPoolDomain = userPool.addDomain("HostedDomain", {
      cognitoDomain: { domainPrefix: `signflow-${this.account}` },
    });
    const userPoolClient = userPool.addClient("AlbClient", {
      generateSecret: true,
      authFlows: { userPassword: false, userSrp: false },
      oAuth: {
        flows: { authorizationCodeGrant: true },
        scopes: [cognito.OAuthScope.OPENID, cognito.OAuthScope.EMAIL],
        callbackUrls: [`https://${applicationDomain.valueAsString}/oauth2/idpresponse`],
      },
    });

    const albSecurityGroup = new ec2.SecurityGroup(this, "LoadBalancerSecurityGroup", { vpc });
    albSecurityGroup.addIngressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(80), "HTTP redirect");
    albSecurityGroup.addIngressRule(ec2.Peer.anyIpv4(), ec2.Port.tcp(443), "HTTPS application");
    const loadBalancer = new elbv2.ApplicationLoadBalancer(this, "LoadBalancer", {
      vpc,
      internetFacing: true,
      securityGroup: albSecurityGroup,
      vpcSubnets: { subnetType: ec2.SubnetType.PUBLIC },
    });
    loadBalancer.setAttribute("deletion_protection.enabled", "false");
    loadBalancer.setAttribute("idle_timeout.timeout_seconds", "240");
    const accessLogs = new s3.Bucket(this, "LoadBalancerAccessLogs", {
      blockPublicAccess: s3.BlockPublicAccess.BLOCK_ALL,
      encryption: s3.BucketEncryption.S3_MANAGED,
      enforceSSL: true,
      lifecycleRules: [{ expiration: cdk.Duration.days(90) }],
      removalPolicy: cdk.RemovalPolicy.RETAIN,
    });
    loadBalancer.logAccessLogs(accessLogs, "alb");
    const targetGroup = new elbv2.ApplicationTargetGroup(this, "WebTargetGroup", {
      vpc,
      protocol: elbv2.ApplicationProtocol.HTTP,
      port: 3000,
      targetType: elbv2.TargetType.IP,
      healthCheck: { path: "/", healthyHttpCodes: "200" },
      deregistrationDelay: cdk.Duration.seconds(30),
    });
    webService.attachToApplicationTargetGroup(targetGroup);
    webService.connections.allowFrom(loadBalancer, ec2.Port.tcp(3000), "ALB to web");

    const httpsListener = new elbv2.CfnListener(this, "HttpsListener", {
      loadBalancerArn: loadBalancer.loadBalancerArn,
      port: 443,
      protocol: "HTTPS",
      sslPolicy: "ELBSecurityPolicy-TLS13-1-2-2021-06",
      certificates: [{ certificateArn: certificateArn.valueAsString }],
      defaultActions: [
        {
          type: "authenticate-cognito",
          order: 1,
          authenticateCognitoConfig: {
            userPoolArn: userPool.userPoolArn,
            userPoolClientId: userPoolClient.userPoolClientId,
            userPoolDomain: userPoolDomain.domainName,
            onUnauthenticatedRequest: "authenticate",
            scope: "openid email",
          },
        },
        { type: "forward", order: 2, targetGroupArn: targetGroup.targetGroupArn },
      ],
    });
    webService.node.addDependency(httpsListener);
    new elbv2.CfnListener(this, "HttpRedirectListener", {
      loadBalancerArn: loadBalancer.loadBalancerArn,
      port: 80,
      protocol: "HTTP",
      defaultActions: [{
        type: "redirect",
        redirectConfig: { protocol: "HTTPS", port: "443", statusCode: "HTTP_301" },
      }],
    });

    new cdk.CfnOutput(this, "LoadBalancerDnsName", { value: loadBalancer.loadBalancerDnsName });
    new cdk.CfnOutput(this, "ApplicationUrl", { value: `https://${applicationDomain.valueAsString}` });
    new cdk.CfnOutput(this, "UserPoolId", { value: userPool.userPoolId });
    new cdk.CfnOutput(this, "AgentRuntimeArn", { value: runtime.attrAgentRuntimeArn });
    new cdk.CfnOutput(this, "ProjectsTableName", { value: projects.tableName });
  }
}
