const assert = require('node:assert/strict');
const test = require('node:test');
const {
  buildPrompt,
  createArtworkResponse,
  imageSize,
  resetRateLimits,
  validateRequest,
} = require('./service');

function request(overrides = {}) {
  return {
    body: {
      model: 'gpt-image-2.5-flare',
      style: 'traditional',
      aspectRatio: 'portrait',
      title: 'Ganesh Chaturthi',
      subject: 'Lord Ganesha with marigolds and diyas',
      description: 'A family temple celebration',
      guidance: 'Warm maroon and gold palette',
      palette: 'maroon',
      layout: 'hero-left',
      inspirationIds: ['split-devotional'],
      contentBlocks: ['branding', 'title', 'schedule', 'venue'],
      scheduleItemCount: 3,
    },
    env: {
      OPENAI_API_KEY: 'test-key',
    },
    fetchImpl: async () => ({
      ok: true,
      headers: new Headers({ 'x-request-id': 'request-123' }),
      json: async () => ({ data: [{ b64_json: 'aW1hZ2U=' }] }),
    }),
    ...overrides,
  };
}

test.beforeEach(resetRateLimits);

test('requires a local OpenAI key', async () => {
  const response = await createArtworkResponse(request({ env: {} }));
  assert.equal(response.status, 503);
  assert.match(response.body.error, /OPENAI_API_KEY/);
});

test('validates model, style and supplied text', () => {
  assert.throws(
    () => validateRequest({ model: 'unsupported', title: 'Event', subject: 'Temple' }),
    /not allowed/,
  );
  assert.throws(
    () => validateRequest({ title: '', subject: 'Temple' }),
    /required/,
  );
  assert.throws(
    () => validateRequest({ ...request().body, layout: 'free-form' }),
    /layout is not allowed/i,
  );
  assert.throws(
    () => validateRequest({ ...request().body, inspirationIds: ['unknown-reference'] }),
    /unsupported item/i,
  );
});

test('constructs a constrained no-text prompt', () => {
  const input = validateRequest(request().body);
  const prompt = buildPrompt(input);
  assert.match(prompt, /Ganesh Chaturthi/);
  assert.match(prompt, /Do not include any words/);
  assert.match(prompt, /negative space/);
  assert.match(prompt, /devotional subject within the left 43 percent/);
  assert.match(prompt, /deep maroon #2e1118/);
  assert.match(prompt, /split devotional|warm parchment/i);
  assert.match(prompt, /3 schedule rows/);
});

test('maps requested aspect ratios to supported image sizes', () => {
  assert.equal(imageSize('portrait'), '1024x1536');
  assert.equal(imageSize('landscape'), '1536x1024');
  assert.equal(imageSize('square'), '1024x1024');
});

test('calls OpenAI without exposing the API key in the response', async () => {
  let providerRequest;
  const response = await createArtworkResponse(request({
    fetchImpl: async (url, options) => {
      providerRequest = { url, options };
      return {
        ok: true,
        headers: new Headers({ 'x-request-id': 'request-123' }),
        json: async () => ({ data: [{ b64_json: 'aW1hZ2U=' }] }),
      };
    },
  }));

  assert.equal(response.status, 200);
  assert.equal(response.body.imageDataUrl, 'data:image/png;base64,aW1hZ2U=');
  assert.equal(response.body.requestId, 'request-123');
  assert.equal(providerRequest.url, 'https://api.openai.com/v1/images/generations');
  assert.equal(providerRequest.options.headers.Authorization, 'Bearer test-key');
  assert.doesNotMatch(JSON.stringify(response), /test-key/);
});

test('limits the local application to five requests per window', async () => {
  for (let index = 0; index < 5; index += 1) {
    const response = await createArtworkResponse(request({ now: 1000 }));
    assert.equal(response.status, 200);
  }
  const limited = await createArtworkResponse(request({ now: 1000 }));
  assert.equal(limited.status, 429);
  assert.ok(Number(limited.headers['Retry-After']) > 0);
});

test('returns a safe provider error', async () => {
  const response = await createArtworkResponse(request({
    fetchImpl: async () => ({
      ok: false,
      status: 429,
      headers: new Headers({ 'x-request-id': 'provider-request' }),
    }),
  }));
  assert.equal(response.status, 502);
  assert.equal(response.body.requestId, 'provider-request');
  assert.doesNotMatch(JSON.stringify(response), /test-key/);
});
