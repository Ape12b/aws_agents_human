import json,re
from pathlib import Path
from collections import defaultdict
from PIL import Image,ImageDraw,ImageFont
out=Path('docs/manual-comparison');data=json.loads((out/'opticutter-comparison.json').read_text());project=json.loads((out/'signflow-recorded-project.json').read_text())
W,H=2400,1350;im=Image.new('RGB',(W,H),'#f3f6f5');d=ImageDraw.Draw(im)
font=lambda n,b=False:ImageFont.truetype('C:/Windows/Fonts/'+('arialbd.ttf' if b else 'arial.ttf'),n)
ink='#123e38';muted='#526861';green='#177e68';manual='#b2bdb8';line='#dbe3df'
def text(x,y,s,n=26,b=False,c=ink):d.text((x,y),s,font=font(n,b),fill=c)
text(80,42,'Saving time for the things',76,True);text(80,127,'that actually need people.',76,True)
text(84,247,'20:27',94,True);text(84,355,'Manual processing time',34,c=muted)
text(925,247,'39.0 sec',94,True);text(925,355,'Recorded automated workflow',34,c=muted)
text(1750,274,'20 rows · 211 signs',34,True);text(1750,322,'7 materials · CSV exported',29,c=muted)
d.line((80,424,2320,424),fill='#c7d5ce',width=2)
# Totals from the manually supplied source brief, independent of model output.
manual_totals=defaultdict(int)
brief=Path('docs/demo-20-sign-brief.txt').read_text(encoding='utf-8')
for m in re.finditer(r'(?m)^(\d+) .*?fabricated from 1/8-inch ([^.]+)\.',brief):manual_totals[m[2]]+=int(m[1])
actual=defaultdict(int)
for row in project['sign_items']:actual[row['requested_material'].lower()]+=row['quantity']
materials=['non-glare acrylic','clear acrylic','aluminum','expanded PVC','aluminum composite','polycarbonate','stainless steel'];names=['Non-glare acrylic','Clear acrylic','Aluminum','PVC','ACM','Polycarbonate','Stainless steel']
a=[manual_totals[m] for m in materials];b=[actual[m.lower()] for m in materials];assert sum(a)==sum(b)==211
# Lower charts are matched-export algorithm checks, not the recorded app defaults.
labels=['ACM','Clear acrylic*','PVC','Acrylic mix*','Steel + PC*'];counts=[sum(s[2] for s in r['stock']) for r in data];sf=[r['signflow_same_export_batches']['zero_allowances']['sheets'] for r in data]
util=[100*sum(p['width']*p['height']*p['quantity'] for p in r['parts'])/sum(s[0]*s[1]*s[2] for s in r['stock']) for r in data];sfutil=[r['signflow_same_export_batches']['zero_allowances']['utilization'] for r in data]
def panel(x,title,subtitle,labels,left,right,maxv,legend1,percent=False):
 width=728;top=460;d.rounded_rectangle((x,top,x+width,1210),radius=22,fill='white',outline=line,width=2)
 text(x+28,484,title,31,True);text(x+28,532,subtitle,23,c=muted)
 d.rounded_rectangle((x+28,586,x+49,602),radius=3,fill=manual);text(x+60,576,legend1,23,c=muted)
 d.rounded_rectangle((x+340,586,x+361,602),radius=3,fill=green);text(x+372,576,'SignFlow',23,c=muted)
 bx=x+221;bw=width-286;start=658;step=65 if len(labels)==7 else 89
 for k in range(5):
  xx=bx+bw*k/4;d.line((xx,start-13,xx,1122),fill='#edf1ee',width=1);text(xx-10,1144,str(round(maxv*k/4))+('%' if percent else ''),20,c=muted)
 for i,(label,v1,v2) in enumerate(zip(labels,left,right)):
  y=start+i*step;text(x+25,y+9,label,24,c=ink)
  for v,yy,color in [(v1,y,manual),(v2,y+23,green)]:
   d.rounded_rectangle((bx,yy,bx+bw*v/maxv,yy+17),radius=4,fill=color)
   s=f'{v:.1f}%' if percent else str(int(v));text(bx+bw*v/maxv+8,yy-6,s,21,True,c=ink)
 text(x+28,1180,'Sign counts' if legend1=='Manual brief' else ('Used area ÷ total stock area' if percent else 'Required stock sheets'),20,c=muted)
panel(80,'Signs by material','Manual brief vs extracted schedule',names,a,b,140,'Manual brief')
panel(836,'Sheets by material group','Matched-export algorithm check',labels,counts,sf,4,'OptiCutter')
panel(1592,'Sheet utilization','Matched-export algorithm check',labels,util,sfutil,100,'OptiCutter',True)
text(82,1240,'Sheet charts: identical exported batches and stock sizes, with zero margin and kerf.',24,c=muted)
text(82,1280,'* Export groups retained: clear excludes reception; acrylic mix includes reception; steel + PC combines both. Aluminum export not supplied.',22,c=muted)
im.save(out/'final-slide-preview.png');im.resize((1920,1080),Image.Resampling.LANCZOS).save(out/'final-slide-preview-1080.png')
