// Run against an isolated local preview: SHEET_TEST_URL=http://localhost:3001 node tests/sheet.e2e.cjs
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
(async () => {
  const base = process.env.SHEET_TEST_URL || 'http://localhost:3001';
  const browser = await chromium.launch({channel: 'msedge', headless: true});
  try {
    const page = await browser.newPage({ viewport: {width: 1440, height: 1000} });
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    await page.goto(base + '/new');
    await page.getByLabel('Approved project summary').fill('Project: Editable sheet UI test\n2 room identification signs, 8 x 10 inches, fabricated from 1/8-inch non-glare acrylic and painted black. Interior installation.\n3 wayfinding signs, 60 x 10 inches, fabricated from 1/8-inch aluminum.');
    await page.getByRole('button', {name: 'Create editable project sheet'}).click();
    await page.waitForURL('**/projects/**');
    await page.getByRole('heading', {name: 'Project sign sheet'}).waitFor();
    assert.equal(await page.getByLabel('Item S002 description').inputValue(), 'wayfinding signs');
    await page.getByLabel('Item S002 material used').selectOption('ACRYLIC-NG-125-48X96');
    await page.getByText('I approve this material change').waitFor();
    assert.equal(await page.getByRole('button', {name:'Gauge materials', exact:true}).isDisabled(), true);
    await page.getByRole('button', {name:'Save sheet', exact:true}).click();
    await page.getByRole('status').filter({hasText:'Sheet saved'}).waitFor();
    await page.getByRole('button', {name:'Gauge materials', exact:true}).click();
    await page.getByText('Some items need attention', {exact:false}).waitFor();
    await page.getByLabel('I approve this material change').check();
    await page.getByRole('button', {name:'Save sheet', exact:true}).click();
    await page.getByRole('status').filter({hasText:'Sheet saved'}).waitFor();
    await page.getByRole('button', {name:'Gauge materials', exact:true}).click();
    await page.getByRole('heading', {name:'Sheet utilization', exact:true}).waitFor();
    const response = await page.request.get(base + '/api/projects/' + page.url().split('/').pop());
    const project = await response.json();
    assert.deepEqual(project.gauging_issues, {});
    assert.equal(project.plan.sheet_calculations[0].quantity, 5);
    assert.equal(await page.getByRole('button', {name:'Research larger stock'}).count(), 0);
    await page.evaluate(() => window.scrollTo(0,0));
    if (process.env.SHEET_SCREENSHOT) await page.screenshot({path:process.env.SHEET_SCREENSHOT, fullPage:true});
    assert.equal(await page.getByText('Material change approved', {exact:true}).count(), 1);
    assert.equal(await page.getByText('I approve this material change').count(), 0);
    assert.deepEqual(errors, []);
    console.log('PASS: intake, short names, dropdown, conflict gating, explicit approval, save and gauging through the UI');
  } finally { await browser.close(); }
})().catch(e => {console.error(e); process.exitCode=1;});
