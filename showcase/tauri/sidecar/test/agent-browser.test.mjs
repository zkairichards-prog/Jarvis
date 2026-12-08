import assert from 'node:assert/strict';
import { createAgentBrowser, loadPublicPage } from '../agent-browser.mjs';

for (const url of ['file:///etc/passwd', 'http://127.0.0.1/', 'http://[::1]/',
  'http://169.254.169.254/', 'https://user:password@example.com/', 'https://example.com:8443/']) {
  await assert.rejects(loadPublicPage(url, AbortSignal.timeout(100)));
}

let enabled = false;
let loaded = 0;
const disabled = createAgentBrowser({
  allowed: () => enabled,
  launch: async () => assert.fail('should not start a browser'),
  load: async () => { loaded++; },
});
await assert.rejects(disabled.tools[0].execute({ url: 'https://example.com/' }), /switched off/);
enabled = true;
await assert.rejects(disabled.tools[0].execute({ url: 'https://example.com/' }, {
  signal: AbortSignal.abort(new Error('Cancelled')),
}), /Cancelled/);
assert.equal(loaded, 0);

if (process.env.JARVIS_BROWSER_TEST === '1') {
  const requests = [];
  const first = 'https://example.com/';
  const testExecutable = process.env.JARVIS_BROWSER_TEST_EXECUTABLE;
  const launch = testExecutable ? async () => {
    const { chromium } = await import('playwright-core');
    return chromium.launch({ executablePath: testExecutable, headless: true });
  } : undefined;
  const worker = createAgentBrowser({
    launch,
    load: async (url) => {
      requests.push(url);
      return {
        url, type: 'text/html',
        body: url === first
          ? '<title>Fixture</title><p>Research notes</p><script>document.body.append("PAGE_SCRIPT_RAN")</script><a href="/next">Next result</a><a href="http://127.0.0.1">Private</a><p>' + 'a'.repeat(12500) + '</p>'
          : '<title>Next page</title><p>Followed the link.</p>',
      };
    },
  });
  try {
    const [open, follow, read] = worker.tools.map((tool) => tool.execute);
    const view = JSON.parse(await open({ url: first }));
    assert.equal(view.title, 'Fixture');
    assert.match(view.text, /Research notes/);
    assert.doesNotMatch(view.text, /PAGE_SCRIPT_RAN/);
    assert.deepEqual(view.links, [{ index: 1, text: 'Next result', url: 'https://example.com/next' }]);
    assert.equal(view.nextOffset, 12000);
    assert.equal(JSON.parse(await read({ offset: view.nextOffset })).nextOffset, null);
    assert.match(JSON.parse(await follow({ index: 1 })).text, /Followed the link/);
    await assert.rejects(follow({ index: 1 }), /current page/);
    assert.deepEqual(requests, [first, 'https://example.com/next']);
  } finally { await worker.close(); }
  console.log('Agent browser Chromium navigation passed.');
}
console.log('Agent browser policy checks passed.');
