const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const ts = require('typescript');
const Module = require('node:module');
const path = require('node:path');
const filename = path.resolve(__dirname, '../lib/api.ts');
const compiled = ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
  compilerOptions: { module: ts.ModuleKind.CommonJS, target: ts.ScriptTarget.ES2022 },
}).outputText;
const loaded = new Module(filename, module);
loaded._compile(compiled, filename);
const { api } = loaded.exports;

for (const status of [504, 502]) {
  test(`HTTP ${status} does not expose gateway HTML`, async (t) => {
    t.mock.method(global, 'fetch', async () => new Response('<html>gateway error</html>', {
      status, headers: { 'Content-Type': 'text/html' },
    }));
    await assert.rejects(api.createProject('brief'), (error) => {
      assert.equal(error.message.includes('<html>'), false);
      if (status === 504) assert.match(error.message, /Check the project list/);
      return true;
    });
  });
}
test('plain validation errors remain actionable', async (t) => {
  t.mock.method(global, 'fetch', async () => new Response('Confirm the stock sheet size.', {status: 422}));
  await assert.rejects(api.createProject('brief'), /Confirm the stock sheet size/);
});
