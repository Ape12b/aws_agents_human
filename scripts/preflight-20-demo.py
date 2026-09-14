import json,time,urllib.request
from pathlib import Path
brief=Path("docs/demo-20-sign-brief.txt").read_text(encoding="utf-8")
start=time.perf_counter()
req=urllib.request.Request("http://localhost:3002/api/projects/intake",data=json.dumps({"source_summary":brief}).encode(),headers={"Content-Type":"application/json"})
with urllib.request.urlopen(req,timeout=100) as r: project=json.load(r)
elapsed=time.perf_counter()-start
Path("docs/manual-comparison/preflight-project.json").write_text(json.dumps(project,indent=2),encoding="utf-8")
print(json.dumps({"intake_seconds":round(elapsed,3),"id":project["id"],"rows":[{k:i.get(k) for k in ["line_item_id","description","quantity","width_in","height_in","panel_material_id","sign_family"]} for i in project["sign_items"]]},indent=2))
