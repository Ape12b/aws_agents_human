"""Set a generated permanent password on the isolated reviewer user only."""
import json,secrets,string,subprocess
from pathlib import Path
folder=Path("infrastructure/cdk.out/reviewer")
def aws(*args):
 r=subprocess.run(["aws",*args,"--profile","signflow","--region","us-east-1","--output","json"],capture_output=True,text=True)
 if r.returncode:raise RuntimeError(r.stderr)
 return json.loads(r.stdout) if r.stdout.strip() else {}
stack=aws("cloudformation","describe-stacks","--stack-name","SignFlowReviewer20260916")["Stacks"][0]
assert stack["StackStatus"]=="CREATE_COMPLETE",stack["StackStatus"]
outputs={x["OutputKey"]:x["OutputValue"] for x in stack["Outputs"]}
assert outputs["UserPool"]!="us-east-1_LMo6YtLOK"
p=folder/"credentials.json"
if p.exists():cfg=json.loads(p.read_text())
else:
 cfg={"url":outputs["URL"],"username":"reviewer@signflow.example","password":"SF!"+''.join(secrets.choice(string.ascii_letters+string.digits) for _ in range(21))+"9aA","expires":"2026-09-17T04:00:00Z"}
 p.write_text(json.dumps(cfg,indent=2))
assert cfg["username"]=="reviewer@signflow.example"
password_input=folder/"password_input.json"
password_input.write_text(json.dumps({"UserPoolId":outputs["UserPool"],"Username":cfg["username"],"Password":cfg["password"],"Permanent":True}))
try:aws("cognito-idp","admin-set-user-password","--cli-input-json","file://"+password_input.as_posix())
finally:password_input.unlink()
user=aws("cognito-idp","admin-get-user","--user-pool-id",outputs["UserPool"],"--username",cfg["username"])
assert user["UserStatus"]=="CONFIRMED"
(folder/"outputs.json").write_text(json.dumps(outputs,indent=2))
print("Reviewer user confirmed. Credentials saved only under ignored cdk.out.")
