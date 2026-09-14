from pathlib import Path
import json,subprocess
from PIL import Image,ImageDraw,ImageFont
root=Path.cwd();out=root/'docs/manual-comparison';assets=out/'architecture';assets.mkdir(exist_ok=True);tmp=root/'infrastructure/cdk.out/final-video';tmp.mkdir(exist_ok=True)
ff=root/'infrastructure/cdk.out/video-deps/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
BG='#f3f6f5';INK='#143e38';MUTED='#50675f';GREEN='#177e68';BORDER='#d4e0d9'
font=lambda n,b=False:ImageFont.truetype('C:/Windows/Fonts/'+('arialbd.ttf' if b else 'arial.ttf'),n)
def canvas(title,sub):
 im=Image.new('RGB',(1920,1080),BG);d=ImageDraw.Draw(im);d.text((70,50),title,font=font(58,True),fill=INK);d.text((72,132),sub,font=font(28),fill=MUTED);return im,d
def txt(d,x,y,s,n=28,b=False,c=INK):d.text((x,y),s,font=font(n,b),fill=c)
def box(d,rect,title,lines,dark=False):
 d.rounded_rectangle(rect,radius=16,fill=INK if dark else 'white',outline=BORDER,width=2);x,y=rect[0]+24,rect[1]+22;txt(d,x,y,title,31,True,'white' if dark else INK)
 for i,line in enumerate(lines):txt(d,x,y+49+i*35,line,25,False,'#dcece5' if dark else MUTED)
def arrow(d,a,b):
 d.line((a,b),fill=GREEN,width=4);x,y=b;d.polygon([(x,y),(x-12,y-7),(x-12,y+7)],fill=GREEN)
# Professional introduction, visually consistent with the app and closing slide.
im=Image.new('RGB',(1920,1080),BG);d=ImageDraw.Draw(im)
d.rounded_rectangle((80,70,182,172),radius=18,fill=INK);txt(d,100,94,'SF',45,True,'white');txt(d,205,91,'SignFlow',52,True);txt(d,208,151,'Architectural signage planning',25,c=MUTED)
txt(d,82,295,'From sign brief',79,True);txt(d,82,389,'to material plan.',79,True)
for i,line in enumerate(['Turn approved project descriptions into','editable sign schedules and calculated','sheet requirements.']):txt(d,85,535+i*49,line,33,c=MUTED)
d.rounded_rectangle((85,760,823,842),radius=14,fill=INK);txt(d,112,783,'People review. SignFlow handles repeated entry.',28,True,'white')
# Native vector-style illustration of the three product outputs.
for j,(title,subtitle) in enumerate([('Approved brief','Project requirements'),('Editable schedule','Quantities and materials'),('Sheet layout','Calculated stock plan')]):
 x=1075;y=270+j*228;d.rounded_rectangle((x,y,1810,y+184),radius=18,fill='white',outline=BORDER,width=2)
 txt(d,x+32,y+25,title,33,True);txt(d,x+32,y+73,subtitle,27,c=MUTED)
 if j==0:
  for k,w in enumerate([235,195,260]):d.rounded_rectangle((x+420,y+36+k*32,x+420+w,y+46+k*32),radius=4,fill='#b9d2c7')
 elif j==1:
  for row in range(3):
   for col in range(3):d.rectangle((x+420+col*84,y+34+row*33,x+491+col*84,y+57+row*33),fill='#d4e6dd' if row else '#75b59b')
 else:
  for left,top,right,bottom,c in [(1495,y+26,1577,y+96,'#8dc1ac'),(1583,y+26,1665,y+96,'#8dc1ac'),(1495,y+102,1665,y+143,'#b9d2c7'),(1671,y+26,1768,y+143,'#d8c5e2')]:d.rectangle((left,top,right,bottom),fill=c)
 if j<2:
  d.line((1435,y+189,1435,y+215),fill=GREEN,width=4);d.polygon([(1435,y+221),(1427,y+210),(1443,y+210)],fill=GREEN)
txt(d,85,990,'A real 20-item example: manual processing, assisted workflow and the architecture behind it.',27,c=MUTED)
im.save(assets/'00-introduction.png')
im,d=canvas('Architecture: AI extraction, code-based calculations','AWS deployment architecture. The recorded demonstration runs locally with real Bedrock inference.')
box(d,(70,235,375,400),'Estimator',['Approved brief','Review and decisions']);box(d,(425,235,835,400),'Cognito + ALB',['Authenticated HTTPS','Next.js on Fargate']);box(d,(885,235,1355,400),'FastAPI on Fargate',['Project workflow and validation','Material gauging'],True);box(d,(1405,235,1850,400),'DynamoDB',['Project versions and audit trail','Saved schedules and plans'])
for a,b in [(375,425),(835,885),(1355,1405)]:arrow(d,(a,320),(b,320))
d.line((1120,400,1120,450),fill=GREEN,width=4);box(d,(885,450,1355,565),'Strands + Bedrock',['Nova Lite extracts typed rows']);txt(d,72,480,'SHEET CALCULATION',30,True);txt(d,72,527,'Genetic search + best-fit guillotine placement',34,True)
steps=[('1  Group & fit','Separate materials; choose stock.','4 × 8 ft first, then 5 × 10 ft.'),('2  Search layouts','Vary part order and rotation.','40 candidates × 60 generations.'),('3  Keep the best','Fewest sheets first; larger offcut next.','Retain elites and rotation baselines.')]
for i,(title,a,b) in enumerate(steps):box(d,(70+i*600,630,630+i*600,810),title,[a,b])
txt(d,75,875,'0.25-inch edge margins     0.125-inch kerf     Fixed seed: 42',30,True)
txt(d,75,936,'Heuristic rectangular nesting; stock-size combinations are not jointly optimized.',27,c=MUTED)
txt(d,75,991,'AgentCore is supported as an optional runtime; direct Bedrock calls are the active extraction path.',24,c=MUTED);im.save(assets/'01-overall-architecture.png')
im,d=canvas('Two Strands agents with distinct responsibilities','Amazon Bedrock Nova Lite powers extraction and supplier-result relevance filtering.')
box(d,(70,240,920,850),'Intake agent: signflow_intake',[])
box(d,(1000,240,1850,850),'Stock research: larger_stock_research',[])
for x,lines in [(105,[('Input','Approved brief and any clarification'),('Agent work','Extract sign rows into a typed schema'),('Large briefs','Four-item batches; at most four concurrent'),('Checks','Preserve row count; fail incomplete extraction'),('Output','Editable schedule with requested materials')]),(1035,[('Trigger','A panel cannot fit either standard stock size'),('Retrieval code','Fetch search snippets and supplier evidence'),('Agent work','Select relevant supplier-result indices'),('Boundary','Treat retrieved text as untrusted evidence'),('Output','Advisory leads for human confirmation')])]:
 for i,(label,value) in enumerate(lines):
  yy=333+i*94;txt(d,x,yy,label.upper(),21,True,GREEN);txt(d,x,yy+31,value,27)
d.rounded_rectangle((70,910,1850,1010),radius=16,fill=INK);txt(d,103,942,'People review material substitutions and supplier leads. Calculation code determines sheet layouts.',30,True,'white');im.save(assets/'02-strands-agents.png')
# Purpose-built animated process diagram, not a recording.
labels=[('Approved brief','Estimator supplies facts'),('Strands extraction','Nova Lite structures rows'),('Human review','Resolve material conflicts'),('Material gauging','Check stock and quantities'),('Sheet layouts','Place parts with rotation'),('CSV handoff','Export the saved plan')]
colors=['#b17a35','#7459a5','#b17a35',GREEN,GREEN,GREEN]
details=['Start with the estimator-approved sign brief.','Extract one typed row per sign item; keep requested materials.','The estimator checks facts and resolves material substitutions.','Use dimensions, quantities and materials to select stock.','Search part order and rotation, then calculate sheet layouts.','Export a versioned material plan without re-entering the schedule.']
for i in range(100):
 t=i/10;phase=min(5,int(t/1.55));im,d=canvas('The workflow, with people at the decision points','Animated process diagram. AI structures the brief; calculation code produces the material plan.')
 for j,(title,sub) in enumerate(labels):
  x=70+j*302;active=j==phase;fill=colors[j] if active else 'white';fg='white' if active else INK
  d.rounded_rectangle((x,350,x+270,540),radius=18,fill=fill,outline=colors[j] if active else BORDER,width=4 if active else 2)
  txt(d,x+19,369,f'{j+1:02d}',24,True,'#ffffff' if active else colors[j]);txt(d,x+19,414,title,26,True,fg)
  # Wrap labels explicitly so nothing depends on font auto-fitting.
  words=sub.split();line='';lines=[]
  for word in words:
   test=(line+' '+word).strip()
   if d.textlength(test,font=font(21))>233:lines.append(line);line=word
   else:line=test
  lines.append(line)
  for k,line in enumerate(lines):txt(d,x+19,460+k*27,line,21,c=fg)
  if j<5:arrow(d,(x+275,445),(x+297,445))
 # Moving marker connects the active step to its successor.
 if phase<5:
  progress=(t%1.55)/1.55;xx=70+phase*302+270+32*progress;d.ellipse((xx-7,438,xx+7,452),fill=colors[phase])
 d.rounded_rectangle((70,605,1850,713),radius=18,fill=INK);txt(d,103,642,details[phase],31,True,'white')
 txt(d,76,795,'EXCEPTION PATH',23,True,c=MUTED)
 txt(d,76,840,'Neither standard sheet fits',29,True)
 arrow(d,(475,859),(545,859));box(d,(550,790,1080,925),'Larger-stock research',['Strands filters supplier leads'])
 arrow(d,(1090,859),(1160,859));box(d,(1165,790,1850,925),'Human confirmation',['Confirm stock dimensions and availability'])
 txt(d,76,998,'People',24,True,c='#b17a35');txt(d,245,998,'Strands / Bedrock',24,True,c='#7459a5');txt(d,545,998,'Calculation code',24,True,c=GREEN)
 im.save(tmp/f'flow-{i:03d}.png')
# A source-time counter advances through the full manual recording as the footage speeds up.
duration=json.loads((out/'manual-metadata.json').read_text())['duration']
for i in range(450):
 im=Image.new('RGB',(1920,70),INK);d=ImageDraw.Draw(im);txt(d,45,17,'MANUAL PROCESSING  |  Same 20-item sign package',30,True,'white');elapsed=round(duration*i/449);txt(d,1390,15,f'Source elapsed  {elapsed//60:02d}:{elapsed%60:02d}',34,True,'white');im.save(tmp/f'timer-{i:03d}.png')
def run(args):
 r=subprocess.run([str(ff),'-hide_banner','-loglevel','error','-y',*map(str,args)],capture_output=True,text=True)
 if r.returncode:raise RuntimeError(r.stderr[-2500:])
enc=['-an','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-r','30','-movflags','+faststart','-threads','4']
run(['-i',out/'manual-montage-15s.mp4','-framerate','30','-i',tmp/'timer-%03d.png','-filter_complex','[0:v][1:v]overlay=0:0:shortest=1[out]','-map','[out]','-t','15',*enc,out/'manual-montage-timer.mp4']);print('Manual timer rendered',flush=True)
for n in ['00-introduction','01-overall-architecture','02-strands-agents']:
 run(['-loop','1','-i',assets/(n+'.png'),'-t','10',*enc,assets/(n+'.mp4')])
run(['-framerate','10','-i',tmp/'flow-%03d.png','-t','10',*enc,assets/'03-animated-workflow.mp4']);print('Architecture section rendered',flush=True)
run(['-i',assets/'03-animated-workflow.mp4','-filter_complex','fps=10,scale=1280:720:flags=lanczos,split[a][b];[a]palettegen[p];[b][p]paletteuse','-loop','0',assets/'03-animated-workflow.gif'])
run(['-i',assets/'03-animated-workflow.mp4','-ss','4','-frames:v','1',assets/'03-workflow-preview.png'])
run(['-loop','1','-i',out/'final-slide-preview-1080.png','-t','15',*enc,out/'replacement-final-slide.mp4'])
parts=[assets/'00-introduction.mp4',out/'manual-montage-timer.mp4',out/'signflow-20-demo.mp4',assets/'01-overall-architecture.mp4',assets/'02-strands-agents.mp4',assets/'03-animated-workflow.mp4',out/'replacement-final-slide.mp4']
concat=tmp/'final-concat.txt';concat.write_text(''.join("file '"+p.as_posix()+"'\n" for p in parts))
run(['-f','concat','-safe','0','-i',concat,'-c','copy','-movflags','+faststart',out/'signflow-final-demo.mp4']);print('Final demo assembled',flush=True)
