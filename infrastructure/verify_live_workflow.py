"""Launch one temporary Fargate task to verify the deployed API with disposable data.
Uses the web service's existing networking/task role. Does not modify other projects.
Run after deployment: python verify_live_workflow.py [profile] [stack]
Read the returned task's web-container logs for results; the task exits after verification.
"""
import json
import subprocess
import sys
from pathlib import Path

profile = sys.argv[1] if len(sys.argv) > 1 else "signflow"
stack = sys.argv[2] if len(sys.argv) > 2 else "SignFlowStack"

def aws(*args):
    result = subprocess.run(["aws", *args, "--profile", profile, "--region", "us-east-1", "--output", "json"],capture_output=True,text=True,check=True)
    return json.loads(result.stdout)

resources = aws("cloudformation","list-stack-resources","--stack-name",stack)["StackResourceSummaries"]
cluster = next(r["PhysicalResourceId"] for r in resources if r["ResourceType"] == "AWS::ECS::Cluster")
web = next(r["PhysicalResourceId"] for r in resources if r["ResourceType"] == "AWS::ECS::Service" and r["LogicalResourceId"].startswith("WebService"))
service = aws("ecs","describe-services","--cluster",cluster,"--services",web)["services"][0]
code = r"""
const assert = require('node:assert/strict');
(async()=>{
  const base = process.env.API_INTERNAL_URL || 'http://api.signflow.local:8080';
  const call = async (path,method='GET',data) => {
    const r = await fetch(base+path,{method,headers:{'Content-Type':'application/json'},body:data?JSON.stringify(data):undefined,signal:AbortSignal.timeout(45000)});
    if(!r.ok)throw Error(method+' '+path+': HTTP '+r.status);
    return r.status===204?null:r.json();
  };
  const brief='Project: Deployment verification '+crypto.randomUUID()+'\n20 wayfinding signs, 30 x 40 inches, fabricated from 1/8-inch aluminum. Interior installation.\n2 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic. Interior installation.\n1 wayfinding sign, 55 x 110 inches, fabricated from 1/8-inch aluminum. Interior installation.';
  let project;
  try {
    await call('/health');
    const start=Date.now();
    project=await call('/projects/intake','POST',{source_summary:brief});
    const intake_ms=Date.now()-start;
    assert.equal(project.source_summary,brief);
    assert.deepEqual(project.sign_items.map(i=>i.quantity),[20,2,1]);
    assert.deepEqual(project.sign_items.map(i=>i.panel_material_id),['ALUMINUM-125','ACRYLIC-NG-125-48X96','ALUMINUM-125']);
    const root='/projects/'+project.id;
    project=await call(root+'/gauge','POST',{version:project.version});
    assert.deepEqual(project.gauging_issues,{});
    assert.equal(project.plan.sheet_calculations.length,3);
    const aluminum=project.plan.sheet_calculations.find(c=>c.material_id==='ALUMINUM-125'&&c.stock_width_in===48);
    assert.equal(aluminum.sheets_required,7);
    project=await call(root+'/sheet','PATCH',{version:project.version,sign_items:project.sign_items,approve_material_changes:[]});
    assert.equal(project.plan.sheet_calculations.length,0);
    project=await call(root+'/archive','POST',{version:project.version});
    assert.ok(project.archived_at);
    project=await call(root+'/restore','POST',{version:project.version});
    assert.equal(project.archived_at,null);
    console.log(JSON.stringify({live_workflow:'passed',intake_ms,rows:3,verified_rotated_sheets:7,checks:['intake','material resolution','gauging','save invalidation','archive','restore']}));
  } finally {
    if(project){
      const current=await call('/projects/'+project.id);
      assert.equal(current.source_summary,brief,'Cleanup is restricted to this exact disposable brief');
      await call('/projects/'+current.id,'DELETE',{version:current.version,confirmation_name:current.name});
      console.log(JSON.stringify({cleanup:'deleted disposable verification project'}));
    }
  }
})().catch(error=>{console.error(error);process.exitCode=1});
"""
request = {"cluster":cluster,"taskDefinition":service["taskDefinition"],"launchType":"FARGATE","count":1,"networkConfiguration":service["networkConfiguration"],"startedBy":"signflow-workflow-verification","overrides":{"containerOverrides":[{"name":"web","command":["node","-e",code]}]}}
output = Path("cdk.out/live-workflow-request.json")
output.parent.mkdir(exist_ok=True)
output.write_text(json.dumps(request),encoding="utf-8")
result=aws("ecs","run-task","--cli-input-json","file://"+str(output))
if result.get("failures"):raise RuntimeError(result["failures"])
task=result["tasks"][0]["taskArn"]
Path("cdk.out/live-workflow-task.txt").write_text(task)
print(task)
