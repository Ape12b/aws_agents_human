from pathlib import Path
import json,subprocess
from PIL import Image,ImageDraw,ImageFont
root=Path.cwd();out=root/'docs/manual-comparison';ff=root/'infrastructure/cdk.out/video-deps/imageio_ffmpeg/binaries/ffmpeg-win-x86_64-v7.1.exe'
font=lambda n,b=False:ImageFont.truetype('C:/Windows/Fonts/'+('arialbd.ttf' if b else 'arial.ttf'),n)
metrics=json.loads((out/'recorded-metrics.json').read_text());duration=metrics['manual_recording_seconds']
# Shared video frame keeps source footage intact beneath readable captions.
over=Image.new('RGBA',(1920,1080),(0,0,0,0));d=ImageDraw.Draw(over);d.rectangle((0,0,1920,60),fill='#143e38');d.text((42,16),'SIGNFLOW  |  Same 20-item brief · live Bedrock · local app · footage at actual speed',font=font(29),fill='white');over.save(out/'app-overlay.png')
card=Image.new('RGB',(1920,1080),'#f3f6f5');d=ImageDraw.Draw(card);d.text((110,95),'Same brief. Less repeated entry.',font=font(64,True),fill='#143e38')
d.text((110,235),'20:27',font=font(100,True),fill='#143e38');d.text((110,350),'Your manual recording',font=font(34),fill='#334a45');d.text((1000,235),f"{metrics['workflow_seconds']:.1f} sec",font=font(100,True),fill='#143e38');d.text((1000,350),'Recorded automated workflow',font=font(34),fill='#334a45')
d.line((110,450,1810,450),fill='#bdccc6',width=2)
d.text((110,500),'20 rows · 211 panels · 7 materials · CSV exported',font=font(43,True),fill='#143e38')
d.text((110,600),'OptiCutter cross-check: 5 of 5 supplied layout counts match',font=font(39,True),fill='#143e38')
d.text((110,660),'Identical exported batches + stock sizes, with zero margin and kerf.',font=font(31),fill='#334a45')
d.text((110,750),'App defaults use margins, kerf and separate materials; totals differ.',font=font(31),fill='#334a45')
d.text((110,875),'One observed run with scripted checks. Estimator review time is additional.',font=font(28),fill='#334a45')
d.text((110,925),'The supplied exports omit aluminum and combine some unlike materials.',font=font(28),fill='#334a45');card.save(out/'comparison-card.png')
def run(args):
 r=subprocess.run([str(ff),'-hide_banner','-loglevel','error','-y',*args],capture_output=True,text=True)
 if r.returncode:raise RuntimeError(r.stderr[-3000:])
enc=['-an','-c:v','libx264','-preset','fast','-crf','20','-pix_fmt','yuv420p','-r','30','-movflags','+faststart','-threads','4']
run(['-i','C:/Users/apri4/Videos/Process_recording.mp4','-i',str(out/'manual-overlay.png'),'-filter_complex',f'[0:v]settb=AVTB,setpts=(PTS-STARTPTS)/{duration/15},fps=30,scale=1810:940:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:(oh-ih)/2:color=0xf3f6f5[v];[v][1:v]overlay=0:0[out]','-map','[out]','-t','15',*enc,str(out/'manual-montage-15s.mp4')]);print('Manual montage rendered',flush=True)
run(['-i',str(out/'signflow-20-uncut.webm'),'-i',str(out/'app-overlay.png'),'-filter_complex','[0:v]fps=30,scale=1920:1000:force_original_aspect_ratio=decrease,pad=1920:1080:(ow-iw)/2:70:color=0xf3f6f5[v];[v][1:v]overlay=0:0[out]','-map','[out]',*enc,str(out/'signflow-20-demo.mp4')]);print('SignFlow real-time video rendered',flush=True)
run(['-loop','1','-i',str(out/'comparison-card.png'),'-t','9',*enc,str(out/'comparison-card.mp4')])
(out/'concat.txt').write_text("file 'manual-montage-15s.mp4'\nfile 'signflow-20-demo.mp4'\nfile 'comparison-card.mp4'\n")
run(['-f','concat','-safe','0','-i',str(out/'concat.txt'),'-c','copy','-movflags','+faststart',str(out/'signflow-before-after.mp4')]);print('Combined before/after video rendered',flush=True)
