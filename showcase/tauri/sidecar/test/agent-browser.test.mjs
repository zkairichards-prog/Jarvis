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

// Authenticated mode adds a persistent-profile interface but never reads password-like fields or crosses CAPTCHA.
{
  let routeHandler, websocketHandler, bodyText = 'Signed in page', currentUrl = 'about:blank', approval = null, passwordFill = 0, normalFill = 0;
  const locator = (field) => ({
    count: async () => field === 'missing' ? 0 : 1,
    evaluate: async (fn) => String(fn).includes('getAttribute') ? (field === 'submit' ? 'submit' : '')
      : { type: field === 'Password' ? 'password' : 'text', autocomplete: field === 'Security code' ? 'one-time-code' : field === 'Username' ? 'username' : '', labels: [{ innerText: field }], name: field },
    fill: async () => { if (field === 'Password') passwordFill++; else normalFill++; },
    click: async () => { bodyText = 'Submitted'; },
  });
  const page = {
    goto: async (url) => { currentUrl = url; }, url: () => currentUrl, title: async () => 'Fixture',
    locator: (selector) => selector === 'body' ? { innerText: async () => bodyText, count: async () => 0 }
      : selector === 'a[href]' ? { evaluateAll: async () => [] } : { count: async () => /captcha/i.test(bodyText) ? 1 : 0 },
    getByLabel: (name) => locator(name), getByPlaceholder: (name) => locator(name),
    getByRole: (role, { name }) => locator(role === 'button' && ['Submit', 'Continue'].includes(name) ? 'submit' : 'missing'),
    waitForLoadState: async () => {},
  };
  const context = { route: async (_pattern, handler) => { routeHandler = handler; }, routeWebSocket: async (_pattern, handler) => { websocketHandler = handler; }, newPage: async () => page, close: async () => {} };
  const verifyDestination = async (value) => {
    const url = new URL(value);
    if (url.hostname === '127.0.0.1' || url.hostname === 'localhost') throw new Error('private destination');
    return url;
  };
  const worker = createAgentBrowser({ authenticated: true, launch: async () => context, verifyDestination, ask: async (opts) => { approval = opts; return 'no'; } });
  try {
    assert.deepEqual(worker.tools.map((tool) => tool.name), ['browser_open', 'browser_follow', 'browser_read', 'browser_fill', 'browser_click']);
    const opened = JSON.parse(await worker.tools[0].execute({ url: 'https://example.com/account' }));
    assert.equal(opened.humanCheck, false);
    await assert.rejects(worker.tools[3].execute({ field: 'Password', text: 'secret' }), /cannot fill sign-in credentials/);
    await assert.rejects(worker.tools[3].execute({ field: 'Security code', text: '123456' }), /cannot fill sign-in credentials/);
    await assert.rejects(worker.tools[3].execute({ field: 'Username', text: 'kai' }), /cannot fill sign-in credentials/);
    assert.equal(passwordFill + normalFill, 0, 'private fields are blocked before fill');
    await worker.tools[3].execute({ field: 'Email', text: 'kai@example.com' });
    assert.equal(normalFill, 1, 'ordinary labeled fields can be filled');
    await assert.rejects(worker.tools[4].execute({ text: 'Submit' }), /did not approve/);
    assert.equal(approval.always, true, 'submit needs a live yes');
    let aborted = false;
    await routeHandler({ request: () => ({ url: () => 'http://127.0.0.1/', resourceType: () => 'document' }), abort: async () => { aborted = true; }, continue: async () => assert.fail('private route continued') });
    assert.equal(aborted, true, 'private network routes are blocked');
    let websocketClosed = false;
    await websocketHandler({ url: () => 'ws://127.0.0.1/socket', close: async () => { websocketClosed = true; }, connectToServer: () => assert.fail('private websocket connected') });
    assert.equal(websocketClosed, true, 'private websocket routes are blocked too');
    bodyText = 'Please verify you are human';
    assert.equal(JSON.parse(await worker.tools[2].execute({ offset: 0 })).humanCheck, true);
    await assert.rejects(worker.tools[4].execute({ text: 'Continue' }), /human verification/);
  } finally { await worker.close(); }
}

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
