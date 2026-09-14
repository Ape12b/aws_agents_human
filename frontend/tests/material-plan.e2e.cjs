const {chromium} = require('playwright');
const assert = require('node:assert/strict');
(async () => {
  const browser = await chromium.launch({channel:'msedge',headless:true});
  const base = process.env.SHEET_TEST_URL || 'http://localhost:3001';
  const page = await browser.newPage({viewport:{width:1440,height:1000}});
  let project;
  try {
    const response = await page.request.post(base+'/api/projects/intake',{data:{source_summary:'Project: Material plan browser verification\n20 wayfinding signs, 30 x 40 inches, 1/8-inch aluminum. Interior installation.\n2 room identification signs, 8 x 10 inches, 1/8-inch non-glare acrylic.\n1 wayfinding sign, 55 x 110 inches, 1/8-inch aluminum.'}});
    assert.equal(response.status(),201);
    project = await response.json();
    await page.goto(base+'/projects/'+project.id);
    await page.getByRole('button',{name:'Gauge materials',exact:true}).click();
    const summary = page.getByRole('region',{name:'Material plan summary'});
    await summary.waitFor();
    const saved = await (await page.request.get(base+'/api/projects/'+project.id)).json();
    const layouts = saved.plan.sheet_calculations;
    const stock = layouts.reduce((a,c)=>a+c.sheets_required*c.stock_width_in*c.stock_height_in,0);
    const used = layouts.reduce((a,c)=>a+c.placements.reduce((n,p)=>n+p.width_in*p.height_in,0),0);
    await summary.getByText((used/stock*100).toFixed(1)+'%',{exact:true}).waitFor();
    assert.equal(await page.locator('.sheet-svg').count(),3);
    await page.getByRole('heading',{name:'aluminum · 60″ × 120″ stock',exact:true}).waitFor();
    const navigation = page.getByLabel('Sheet navigation').first();
    await navigation.getByRole('button',{name:'Next sheet'}).click();
    assert.equal(await navigation.getByLabel('View sheet').inputValue(),'1');
    const downloadPromise = page.waitForEvent('download');
    await page.getByRole('button',{name:'Download material plan (CSV)'}).click();
    const download = await downloadPromise;
    const fs = require('node:fs');
    const csv = fs.readFileSync(await download.path(),'utf8');
    assert.ok(csv.includes('Stock width (in)') && csv.includes('ALUMINUM-125'));
    await page.getByLabel('Item S001 quantity').fill('21');
    assert.equal(await page.getByRole('button',{name:'Download material plan (CSV)'}).isDisabled(),true);
    await summary.getByText('Edits not included',{exact:true}).waitFor();
    await page.reload();
    await summary.waitFor();
    await page.setViewportSize({width:390,height:844});
    assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth <= innerWidth),true);
    await page.setViewportSize({width:1440,height:1000});
    await summary.scrollIntoViewIfNeeded();
    await page.screenshot({path:'infrastructure/cdk.out/material-plan-verified.png'});
    console.log('PASS: multi-material weighted summary, sheet navigation, CSV export, stale-result gating and mobile page width');
  } finally {
    if(project) {const current=await (await page.request.get(base+'/api/projects/'+project.id)).json();await page.request.delete(base+'/api/projects/'+project.id,{data:{version:current.version,confirmation_name:current.name}});}
    await browser.close();
  }
})().catch(e=>{console.error(e);process.exitCode=1;});
