"""Prepare a separate temporary reviewer stack using the existing ALB and cluster."""
import json, subprocess
from pathlib import Path

PROFILE = "signflow"
REGION = "us-east-1"
ACCOUNT = "767398138486"
CLUSTER = "SignFlowStack-ClusterEB0386A7-JC3n0hLib6EE"
OUT = Path("infrastructure/cdk.out/reviewer")
OUT.mkdir(parents=True, exist_ok=True)

def aws(*args):
    r = subprocess.run(["aws", *args, "--profile", PROFILE, "--region", REGION, "--output", "json"], capture_output=True, text=True)
    if r.returncode: raise RuntimeError(r.stderr)
    return json.loads(r.stdout) if r.stdout.strip() else {}

def ref(n): return {"Ref": n}
def att(n,a): return {"Fn::GetAtt": [n,a]}
def resource(t,p,**kw): return {"Type":t,"Properties":p,**kw}
def policy(actions, resources): return {"Effect":"Allow","Action":actions,"Resource":resources}
def assume(service): return {"Version":"2012-10-17","Statement":[{"Effect":"Allow","Principal":{"Service":service},"Action":"sts:AssumeRole"}]}
def env(**kw): return [{"Name":k,"Value":v} for k,v in kw.items()]

lb = next(x for x in aws("elbv2","describe-load-balancers")["LoadBalancers"] if x["DNSName"] == "SignFl-LoadB-W5praSeWNN6F-463280642.us-east-1.elb.amazonaws.com")
services=aws("ecs","describe-services","--cluster",CLUSTER,"--services","SignFlowStack-ApiServiceC9037CF0-zthcaOaBlHb4","SignFlowStack-ProductionService0C624589-BsBZEru0o6Vv")["services"]
api=next(s for s in services if "ApiService" in s["serviceName"])
prod=next(s for s in services if "ProductionService" in s["serviceName"])
prod_image=aws("ecs","describe-task-definition","--task-definition",prod["taskDefinition"])["taskDefinition"]["containerDefinitions"][0]["image"]
repo_name="signflow-reviewer"
try: repo=aws("ecr","describe-repositories","--repository-names",repo_name)["repositories"][0]
except RuntimeError as e:
    if "RepositoryNotFoundException" not in str(e): raise
    repo=aws("ecr","create-repository","--repository-name",repo_name,"--image-scanning-configuration","scanOnPush=true")["repository"]
uri=repo["repositoryUri"]
cutoff="2026-09-17T04:00:00Z"
url="https://signflow.apratim-bajpai.com:8443"
R={}
R["Projects"]=resource("AWS::DynamoDB::Table",{"BillingMode":"PAY_PER_REQUEST","AttributeDefinitions":[{"AttributeName":k,"AttributeType":"S"} for k in ["project_id","status","updated_at"]],"KeySchema":[{"AttributeName":"project_id","KeyType":"HASH"}],"GlobalSecondaryIndexes":[{"IndexName":"status-updated-index","KeySchema":[{"AttributeName":"status","KeyType":"HASH"},{"AttributeName":"updated_at","KeyType":"RANGE"}],"Projection":{"ProjectionType":"ALL"}}]},DeletionPolicy="Retain",UpdateReplacePolicy="Retain")
R["Users"]=resource("AWS::Cognito::UserPool",{"UserPoolName":"SignFlowReviewer20260916","UsernameAttributes":["email"],"MfaConfiguration":"OFF","AdminCreateUserConfig":{"AllowAdminCreateUserOnly":True},"Policies":{"PasswordPolicy":{"MinimumLength":16,"RequireLowercase":True,"RequireUppercase":True,"RequireNumbers":True,"RequireSymbols":True}},"AccountRecoverySetting":{"RecoveryMechanisms":[{"Name":"admin_only","Priority":1}]}})
R["User"]=resource("AWS::Cognito::UserPoolUser",{"UserPoolId":ref("Users"),"Username":"reviewer@signflow.example","MessageAction":"SUPPRESS","UserAttributes":[{"Name":"email","Value":"reviewer@signflow.example"},{"Name":"email_verified","Value":"true"}]})
R["Domain"]=resource("AWS::Cognito::UserPoolDomain",{"UserPoolId":ref("Users"),"Domain":"signflow-reviewer-767398138486"})
R["Client"]=resource("AWS::Cognito::UserPoolClient",{"UserPoolId":ref("Users"),"GenerateSecret":True,"AllowedOAuthFlowsUserPoolClient":True,"AllowedOAuthFlows":["code"],"AllowedOAuthScopes":["openid","email"],"SupportedIdentityProviders":["COGNITO"],"CallbackURLs":[url+"/oauth2/idpresponse"],"ExplicitAuthFlows":["ALLOW_REFRESH_TOKEN_AUTH"],"PreventUserExistenceErrors":"ENABLED","EnableTokenRevocation":True})
R["Logs"]=resource("AWS::Logs::LogGroup",{"RetentionInDays":7})
R["TaskRole"]=resource("AWS::IAM::Role",{"AssumeRolePolicyDocument":assume("ecs-tasks.amazonaws.com"),"Policies":[{"PolicyName":"ReviewerOnly","PolicyDocument":{"Version":"2012-10-17","Statement":[policy(["dynamodb:GetItem","dynamodb:PutItem","dynamodb:UpdateItem","dynamodb:DeleteItem","dynamodb:Query","dynamodb:Scan"],[att("Projects","Arn"),{"Fn::Join":["",[att("Projects","Arn"),"/index/*"]]}]),policy(["bedrock:InvokeModel","bedrock:InvokeModelWithResponseStream"],[f"arn:aws:bedrock:us-east-1:{ACCOUNT}:inference-profile/us.amazon.nova-lite-v1:0"]+[f"arn:aws:bedrock:{region}::foundation-model/amazon.nova-lite-v1:0" for region in ["us-east-1","us-east-2","us-west-2"]])]}}]})
prod_repo=prod_image.split('/',1)[1].split(':')[0].split('@')[0]
R["ExecutionRole"]=resource("AWS::IAM::Role",{"AssumeRolePolicyDocument":assume("ecs-tasks.amazonaws.com"),"Policies":[{"PolicyName":"ImageAndLogs","PolicyDocument":{"Version":"2012-10-17","Statement":[policy(["ecr:GetAuthorizationToken"],["*"]),policy(["ecr:BatchGetImage","ecr:GetDownloadUrlForLayer","ecr:BatchCheckLayerAvailability"],[repo["repositoryArn"],f"arn:aws:ecr:{REGION}:{ACCOUNT}:repository/{prod_repo}"]),policy(["logs:CreateLogStream","logs:PutLogEvents"],[att("Logs","Arn")])]}}]})
def log(name): return {"LogDriver":"awslogs","Options":{"awslogs-group":ref("Logs"),"awslogs-region":REGION,"awslogs-stream-prefix":name}}
def health(cmd):return {"Command":["CMD-SHELL",cmd],"Interval":30,"Timeout":5,"Retries":3,"StartPeriod":60}
R["Task"]=resource("AWS::ECS::TaskDefinition",{"Family":"SignFlowReviewer20260916","Cpu":"1024","Memory":"2048","NetworkMode":"awsvpc","RequiresCompatibilities":["FARGATE"],"RuntimePlatform":{"CpuArchitecture":"ARM64","OperatingSystemFamily":"LINUX"},"TaskRoleArn":att("TaskRole","Arn"),"ExecutionRoleArn":att("ExecutionRole","Arn"),"ContainerDefinitions":[{"Name":"api","Image":uri+":api20260914","Essential":True,"ReadonlyRootFilesystem":True,"Environment":env(APP_ENV="production",AWS_REGION=REGION,DATABASE_BACKEND="dynamodb",DYNAMODB_TABLE=ref("Projects"),ANALYZER_MODE="bedrock",BEDROCK_MODEL_ID="us.amazon.nova-lite-v1:0",PRODUCTION_MANAGER_URL="http://127.0.0.1:8082",DEMO_EXPIRES_AT=cutoff),"LogConfiguration":log("api"),"HealthCheck":health('python -c "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:8080/health\')"')},{"Name":"web","Image":uri+":web20260914","Essential":True,"Environment":env(API_INTERNAL_URL="http://127.0.0.1:8080",HOSTNAME="0.0.0.0",PORT="3000",DEMO_EXPIRES_AT=cutoff),"PortMappings":[{"ContainerPort":3000}],"LogConfiguration":log("web"),"HealthCheck":health("wget -q -O /dev/null http://127.0.0.1:3000/health")},{"Name":"production","Image":prod_image,"Essential":True,"Command":["uvicorn","app.main:app","--host","127.0.0.1","--port","8082"],"LogConfiguration":log("production"),"HealthCheck":health('python -c "import urllib.request; urllib.request.urlopen(\'http://127.0.0.1:8082/health\')"')}]})
R["TaskSecurity"]=resource("AWS::EC2::SecurityGroup",{"GroupDescription":"Isolated reviewer web traffic from ALB only","VpcId":lb["VpcId"],"SecurityGroupIngress":[{"IpProtocol":"tcp","FromPort":3000,"ToPort":3000,"SourceSecurityGroupId":lb["SecurityGroups"][0]}]})
R["ListenerIngress"]=resource("AWS::EC2::SecurityGroupIngress",{"GroupId":lb["SecurityGroups"][0],"IpProtocol":"tcp","FromPort":8443,"ToPort":8443,"CidrIp":"0.0.0.0/0","Description":"Temporary authenticated SignFlow reviewer HTTPS"})
R["Target"]=resource("AWS::ElasticLoadBalancingV2::TargetGroup",{"VpcId":lb["VpcId"],"Protocol":"HTTP","Port":3000,"TargetType":"ip","HealthCheckPath":"/health","TargetGroupAttributes":[{"Key":"deregistration_delay.timeout_seconds","Value":"10"}]})
R["Listener"]=resource("AWS::ElasticLoadBalancingV2::Listener",{"LoadBalancerArn":lb["LoadBalancerArn"],"Port":8443,"Protocol":"HTTPS","SslPolicy":"ELBSecurityPolicy-TLS13-1-2-2021-06","Certificates":[{"CertificateArn":"arn:aws:acm:us-east-1:767398138486:certificate/fa1e80b8-9939-435c-9a25-91169fb03c3c"}],"DefaultActions":[{"Type":"authenticate-cognito","Order":1,"AuthenticateCognitoConfig":{"UserPoolArn":att("Users","Arn"),"UserPoolClientId":ref("Client"),"UserPoolDomain":ref("Domain"),"OnUnauthenticatedRequest":"authenticate","Scope":"openid email","SessionCookieName":"SignFlowReviewerSession","SessionTimeout":3600}},{"Type":"forward","Order":2,"TargetGroupArn":ref("Target")}]})
R["Service"]=resource("AWS::ECS::Service",{"Cluster":CLUSTER,"TaskDefinition":ref("Task"),"DesiredCount":1,"LaunchType":"FARGATE","HealthCheckGracePeriodSeconds":120,"DeploymentConfiguration":{"DeploymentCircuitBreaker":{"Enable":True,"Rollback":True},"MinimumHealthyPercent":100,"MaximumPercent":200},"NetworkConfiguration":{"AwsvpcConfiguration":{"AssignPublicIp":"ENABLED","Subnets":api["networkConfiguration"]["awsvpcConfiguration"]["subnets"],"SecurityGroups":[ref("TaskSecurity")]}},"LoadBalancers":[{"ContainerName":"web","ContainerPort":3000,"TargetGroupArn":ref("Target")}]},DependsOn=["Listener"])
trust=assume("scheduler.amazonaws.com");trust["Statement"][0]["Condition"]={"StringEquals":{"aws:SourceAccount":ACCOUNT},"ArnEquals":{"aws:SourceArn":f"arn:aws:scheduler:{REGION}:{ACCOUNT}:schedule-group/default"}}
R["ExpiryRole"]=resource("AWS::IAM::Role",{"AssumeRolePolicyDocument":trust,"Policies":[{"PolicyName":"DisableReviewerOnly","PolicyDocument":{"Version":"2012-10-17","Statement":[policy(["cognito-idp:AdminDisableUser"],[att("Users","Arn")])]}}]})
R["Expiry"]=resource("AWS::Scheduler::Schedule",{"ScheduleExpression":"at(2026-09-17T04:00:00)","ScheduleExpressionTimezone":"UTC","FlexibleTimeWindow":{"Mode":"OFF"},"State":"ENABLED","Target":{"Arn":"arn:aws:scheduler:::aws-sdk:cognitoidentityprovider:adminDisableUser","RoleArn":att("ExpiryRole","Arn"),"Input":{"Fn::Sub":'{"UserPoolId":"${Users}","Username":"reviewer@signflow.example"}'},"RetryPolicy":{"MaximumEventAgeInSeconds":86400,"MaximumRetryAttempts":10}}},DependsOn=["User"])
template={"AWSTemplateFormatVersion":"2010-09-09","Description":"Isolated SignFlow reviewer access through September 16, 2026 EDT","Resources":R,"Outputs":{"URL":{"Value":url},"UserPool":{"Value":ref("Users")},"ProjectTable":{"Value":ref("Projects")},"Service":{"Value":ref("Service")},"Target":{"Value":ref("Target")},"Logs":{"Value":ref("Logs")}}}
(OUT/"template.json").write_text(json.dumps(template,indent=2))
(OUT/"settings.json").write_text(json.dumps({"repository":uri,"url":url,"cutoff":cutoff}))
print("Prepared template:",len(R),"isolated resources; no owner service or identity changes.")
