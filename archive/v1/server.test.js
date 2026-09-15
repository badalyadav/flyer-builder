const assert = require('node:assert/strict');
const path = require('node:path');
const test = require('node:test');
const { staticFilePath } = require('./server');

test('serves URL-encoded inspiration images from the examples directory', () => {
  const result = staticFilePath('/examples/WhatsApp%20Image%202026-09-01%20at%2010.18.53%20AM.jpeg');
  assert.equal(path.basename(result), 'WhatsApp Image 2026-09-01 at 10.18.53 AM.jpeg');
});

test('rejects traversal and files outside the static allowlist', () => {
  assert.equal(staticFilePath('/examples/%2e%2e/.env'), null);
  assert.equal(staticFilePath('/package.json'), null);
});
