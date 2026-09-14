import csv,json,subprocess
from collections import Counter
from pathlib import Path
results=[]
for n in range(5,10):
 p=Path(f'C:/Users/apri4/Downloads/optiCutter2d ({n}).csv');rows=list(csv.reader(p.open(encoding='utf-8-sig')));stocks=[];parts=Counter();rep=1;reading=False
 for j,r in enumerate(rows):
  if r==['Length','Width','Quantity']:
   k=j+1
   while rows[k][0]!='Total':
    stocks.append([float(rows[k][0]),float(rows[k][1]),int(rows[k][2])]);k+=1
  if r==['Layout ID','Repetition','Length','Width']:
   layout=rows[j+1];rep=int(layout[1]);reading=False
  elif r and r[0]=='Panel length':reading=True
  elif reading and len(r)==5:
   w,h=float(r[0]),float(r[1]);parts[(r[4],min(w,h),max(w,h))]+=rep
  elif not r or len(r)==1:reading=False
 batches=[[label,w,h,q,True] for (label,w,h),q in parts.items()]
 code='from app.tools.sheet_material import calculate_mixed_sheet_material\nimport json\nbatches='+repr(batches)+'\n'
 code+='out={}\nfor name,margin,kerf in [("zero_allowances",0,0),("app_allowances",.25,.125)]:\n try:\n  c=calculate_mixed_sheet_material(material_id="comparison",part_batches=batches,stock_width_in='+repr(stocks[0][0])+',stock_height_in='+repr(stocks[0][1])+',edge_margin_in=margin,kerf_in=kerf)\n  out[name]={"sheets":c.sheets_required,"parts":len(c.placements),"utilization":c.material_utilization_pct}\n except ValueError as e:out[name]={"error":str(e)}\nprint(json.dumps(out))'
 run=subprocess.run(['docker','exec','-i','-e','PYTHONPATH=/build','signflow-sheet-api','python','-'],input=code,text=True,capture_output=True,check=True)
 result={'file':p.name,'stock':stocks,'parts':[{'label':label,'width':w,'height':h,'quantity':q} for (label,w,h),q in parts.items()],'total_parts':sum(parts.values()),'signflow_same_export_batches':json.loads(run.stdout)}
 results.append(result);print(json.dumps(result),flush=True)
Path('docs/manual-comparison/opticutter-comparison.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
