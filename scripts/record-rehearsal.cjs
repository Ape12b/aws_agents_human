// Requires an isolated real-Bedrock rehearsal API behind localhost:3002.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
let activeBrowser;
(async()=>{
 const base=process.env.REHEARSAL_URL||'http://localhost:3002';
 const browser=await chromium.launch({channel:'msedge',headless:true}); activeBrowser=browser;
 const context=await browser.newContext({viewport:{width:1440,height:1000},recordVideo:{dir:'infrastructure/cdk.out/rehearsal',size:{width:1440,height:1000}}});
 const page=await context.newPage(); let project;
 const caption=async text=>page.evaluate(text=>{let c=document.getElementById('rehearsal-caption');if(!c){c=document.createElement('div');c.id='rehearsal-caption';c.style.cssText='position:fixed;bottom:18px;left:50%;transform:translateX(-50%);z-index:9999;padding:13px 22px;border-radius:8px;background:#132e2a;color:white;font:600 16px system-ui;max-width:90%;text-align:center;pointer-events:none;box-shadow:0 4px 20px #0003';document.body.appendChild(c)}c.textContent=text;},text);
 const hold=ms=>page.waitForTimeout(ms);
 try {
   await page.goto(base+'/new');
   const brief='Project: Riverside Clinic – Level 2\n\n100 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. White raised acrylic letters with raster Braille. Interior installation. Use VHB and silicone.\n\n200 wayfinding signs, 60 x 10 inches, fabricated from 1/8-inch aluminum with printed graphics. Interior installation. Use mechanical fasteners.';
   await page.getByLabel('Approved project summary').fill(brief);
   await caption('Local rehearsal • real Amazon Bedrock inference • fictional sample project');await hold(4000);
   await caption('Start with an approved brief. The agent extracts an editable schedule.');
   const response=page.waitForResponse(r=>r.url().endsWith('/api/projects/intake')&&r.request().method()==='POST');
   await page.getByRole('button',{name:'Create editable project sheet'}).click();
   const r=await response;assert.equal(r.status(),201);project=await r.json();assert.deepEqual(project.sign_items.map(i=>i.quantity),[100,200]);
   await page.waitForURL('**/projects/**');await page.getByRole('heading',{name:'Project sign sheet'}).waitFor();
   await caption('Quantities, dimensions and materials stay separate for each sign type.');await hold(4500);
   await page.getByRole('heading',{name:'Project sign sheet'}).scrollIntoViewIfNeeded();
   const second=String(project.sign_items[1].line_item_id);
   await page.getByLabel('Item '+second+' material used').selectOption('ACRYLIC-NG-125-48X96');
   await page.getByText('I approve this material change').waitFor();
   await caption('A material substitution is flagged for explicit review.');await hold(4500);
   await page.getByLabel('Item '+second+' material used').selectOption('ALUMINUM-125');
   await page.getByRole('button',{name:'Save sheet',exact:true}).click();
   await page.getByRole('status').filter({hasText:'Sheet saved'}).waitFor();
   await caption('Keep the requested aluminum, save the sheet, then calculate stock.');await hold(2500);
   await page.getByRole('button',{name:'Gauge materials',exact:true}).click();
   await page.getByRole('region',{name:'Material plan summary'}).waitFor();
   await page.getByRole('region',{name:'Material plan summary'}).scrollIntoViewIfNeeded();
   await caption('Review stock-sheet counts, placed blanks and area-weighted utilization.');await hold(5000);
   const layout=page.locator('section').filter({has:page.getByRole('heading',{name:'aluminum · 48″ × 96″ stock',exact:true})});
   await layout.locator('.sheet-svg').scrollIntoViewIfNeeded();
   await caption('The 60-inch panels rotate onto standard 48 × 96-inch stock.');await hold(4500);
   await layout.getByRole('button',{name:'Next sheet'}).click();await hold(3000);
   await page.getByRole('region',{name:'Material plan summary'}).scrollIntoViewIfNeeded();
   await caption('Export a versioned material plan without re-entering the schedule.');
   const downloaded=page.waitForEvent('download');await page.getByRole('button',{name:'Download material plan (CSV)'}).click();
   const download=await downloaded;await download.saveAs('docs/sample-material-plan.csv');await hold(4500);
   await page.screenshot({path:'docs/rehearsal-result.png'});
   const latest=await(await page.request.get(base+'/api/projects/'+project.id)).json();
   assert.deepEqual(latest.gauging_issues,{});
   console.log(JSON.stringify({rehearsal:'passed',rows:latest.sign_items.length,total_sheets:latest.plan.sheet_calculations.reduce((a,c)=>a+c.sheets_required,0)}));
 } finally {
   if(project){const latest=await(await page.request.get(base+'/api/projects/'+project.id)).json();if(latest.source_summary===project.source_summary)await page.request.delete(base+'/api/projects/'+project.id,{data:{version:latest.version,confirmation_name:latest.name}});}
   await context.close();await page.video().saveAs('docs/signflow-live-rehearsal.webm');await browser.close();
 }
})().catch(async e=>{console.error(e);await activeBrowser?.close();process.exitCode=1;});
