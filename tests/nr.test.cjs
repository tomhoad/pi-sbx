const test = require('node:test');
const assert = require('node:assert/strict');
const { run, request } = require('../kits/new-relic/files/home/.local/bin/nr');
process.env.SBX_NEW_RELIC = 'test-placeholder';

test('uses placeholder and binds NRQL separately', async t => {
  const nrql = "SELECT count(*) FROM Transaction WHERE appName = 'example'";
  t.mock.method(globalThis, 'fetch', async (url, options) => {
    assert.equal(url, 'https://api.newrelic.com/graphql');
    assert.equal(options.headers['API-Key'], 'test-placeholder');
    assert.equal(options.redirect, 'error');
    assert.deepEqual(JSON.parse(options.body).variables, { id: 123, nrql });
    return Response.json({data: {actor: {}}});
  });
  assert.deepEqual(await run(['query', '--account', '123', nrql]), {actor: {}});
});

test('rejects malformed input and reports API errors', async t => {
  assert.throws(() => request(['query', '--account', '-1', 'query']));
  assert.equal(request(['entities', '--domain', 'APM']).variables.filter, "domain = 'APM'");
  t.mock.method(globalThis, 'fetch', async () => Response.json({errors: [{message:'test-placeholder'}]}));
  await assert.rejects(run(['accounts']), /NerdGraph: \[redacted\]/);
  fetch.mock.mockImplementation(async () => new Response(null, {status: 429}));
  await assert.rejects(run(['accounts']), /Rate limited/);
});
