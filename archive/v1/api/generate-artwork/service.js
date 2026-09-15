const ALLOWED_MODELS = new Set([
  'gpt-image-2.5-flare',
  'gpt-image-2.5-sunburst',
]);

const STYLES = {
  traditional: 'traditional Indian devotional art, rich natural colors, intricate but restrained ornament',
  painterly: 'refined hand-painted devotional illustration, soft light, elegant detail',
  photographic: 'tasteful fine-art photography, warm temple lighting, realistic materials',
  minimal: 'minimal premium editorial composition, generous calm negative space, subtle Indian ornament',
  festive: 'joyful Indian festival atmosphere, marigolds, diyas, warm golden light, elegant celebration',
};

const PALETTES = {
  maroon: 'deep maroon #2e1118, temple maroon #561824, antique gold #c99435, warm parchment #f7e7c3',
  saffron: 'burnt saffron #8b2d12, deep umber #46170d, sunrise gold #f2a331, warm cream #fff1c2',
  royal: 'royal indigo #16234c, midnight blue #0a1027, muted gold #d9ae52, soft parchment #e5d4a8',
  emerald: 'temple emerald #17493d, deep green #08271f, ceremonial gold #d5aa4c, pale parchment #dce0b4',
  eclipse: 'midnight indigo #171a39, near-black blue #080b22, warm bronze #d1923b, soft ivory #fff3d0',
};

const LAYOUTS = {
  'hero-top': 'Keep the main visual interest in the upper 40 percent. Preserve calm space through the middle and lower portions for centered title, schedule, call-to-action, and footer layers.',
  'hero-left': 'Keep the devotional subject within the left 43 percent. Preserve the right half as calm, low-detail space for title, date, schedule, and sponsor layers, plus a clean footer strip.',
  'editorial-center': 'Create a balanced centered composition with restrained detail behind the title and a broad low-detail panel across the lower half for structured program information.',
};

const INSPIRATIONS = {
  'split-devotional': 'warm parchment, devotional subject on the left, structured information cards on the right',
  'ceremonial-program': 'deep maroon and antique gold, ornate framing, prominent program panel and devotional hero',
  'festival-hero': 'bright devotional group portrait above a clean cream information area with floral corners',
  'grand-celebration': 'large celebratory hero, strong visual hierarchy, rich flowers, and balanced information columns',
  'community-event': 'emerald and gold evening atmosphere, community photography, and restrained floral ornament',
  'airy-split': 'light parchment background, large devotional subject on the left, and spacious detail areas on the right',
};

const ALLOWED_CONTENT_BLOCKS = new Set([
  'branding',
  'title',
  'date',
  'description',
  'schedule',
  'cta',
  'sponsors',
  'venue',
  'qr-code',
]);

const rateBuckets = new Map();
const MAX_REQUESTS_PER_WINDOW = 5;
const WINDOW_MS = 15 * 60 * 1000;

function jsonResponse(status, body) {
  return {
    status,
    headers: {
      'Content-Type': 'application/json; charset=utf-8',
      'Cache-Control': 'no-store',
    },
    body,
  };
}

function enforceRateLimit(now = Date.now()) {
  const existing = rateBuckets.get('local');
  if (!existing || now - existing.startedAt >= WINDOW_MS) {
    rateBuckets.set('local', { startedAt: now, count: 1 });
    return null;
  }

  if (existing.count >= MAX_REQUESTS_PER_WINDOW) {
    const retryAfter = Math.ceil((WINDOW_MS - (now - existing.startedAt)) / 1000);
    return {
      status: 429,
      headers: {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': 'no-store',
        'Retry-After': String(retryAfter),
      },
      body: { error: 'Generation limit reached. Please wait before creating more artwork.' },
    };
  }

  existing.count += 1;
  return null;
}

function parseBody(body) {
  if (typeof body === 'string') {
    try {
      return JSON.parse(body);
    } catch {
      return null;
    }
  }
  return body && typeof body === 'object' && !Array.isArray(body) ? body : null;
}

function cleanText(value, maximumLength, fieldName, required = false) {
  if (value === undefined || value === null || value === '') {
    if (required) throw new Error(`${fieldName} is required.`);
    return '';
  }
  if (typeof value !== 'string') throw new Error(`${fieldName} must be text.`);
  const cleaned = value.replace(/\s+/g, ' ').trim();
  if (cleaned.length > maximumLength) throw new Error(`${fieldName} is too long.`);
  return cleaned;
}

function cleanStringArray(value, allowedValues, fieldName, maximumItems) {
  if (value === undefined) return [];
  if (!Array.isArray(value)) throw new Error(`${fieldName} must be a list.`);
  if (value.length > maximumItems) throw new Error(`${fieldName} contains too many items.`);
  const cleaned = value.map((item) => cleanText(item, 40, fieldName, true));
  if (new Set(cleaned).size !== cleaned.length) throw new Error(`${fieldName} contains duplicate items.`);
  if (cleaned.some((item) => !allowedValues.has(item))) throw new Error(`${fieldName} contains an unsupported item.`);
  return cleaned;
}

function validateRequest(body) {
  const parsed = parseBody(body);
  if (!parsed) throw new Error('A valid JSON request body is required.');

  const model = cleanText(parsed.model, 40, 'Model') || 'gpt-image-2.5-flare';
  if (!ALLOWED_MODELS.has(model)) throw new Error('The selected image model is not allowed.');

  const style = cleanText(parsed.style, 30, 'Style') || 'traditional';
  if (!Object.hasOwn(STYLES, style)) throw new Error('The selected artwork style is not allowed.');

  const aspectRatio = cleanText(parsed.aspectRatio, 20, 'Aspect ratio') || 'portrait';
  if (!['portrait', 'landscape', 'square'].includes(aspectRatio)) {
    throw new Error('The selected aspect ratio is not allowed.');
  }

  const palette = cleanText(parsed.palette, 30, 'Palette') || 'maroon';
  if (!Object.hasOwn(PALETTES, palette)) throw new Error('The selected palette is not allowed.');

  const layout = cleanText(parsed.layout, 40, 'Layout') || 'hero-top';
  if (!Object.hasOwn(LAYOUTS, layout)) throw new Error('The selected layout is not allowed.');

  const inspirationIds = cleanStringArray(
    parsed.inspirationIds,
    new Set(Object.keys(INSPIRATIONS)),
    'Inspiration references',
    3,
  );
  const contentBlocks = cleanStringArray(parsed.contentBlocks, ALLOWED_CONTENT_BLOCKS, 'Content blocks', 9);
  const scheduleItemCount = parsed.scheduleItemCount === undefined ? 0 : Number(parsed.scheduleItemCount);
  if (!Number.isInteger(scheduleItemCount) || scheduleItemCount < 0 || scheduleItemCount > 5) {
    throw new Error('Schedule item count must be between zero and five.');
  }

  return {
    model,
    style,
    aspectRatio,
    palette,
    layout,
    inspirationIds,
    contentBlocks,
    scheduleItemCount,
    title: cleanText(parsed.title, 70, 'Event title', true),
    description: cleanText(parsed.description, 180, 'Description'),
    subject: cleanText(parsed.subject, 60, 'Visual subject', true),
    guidance: cleanText(parsed.guidance, 300, 'Creative guidance'),
  };
}

function buildPrompt(input) {
  const details = [
    `Create a ${STYLES[input.style]} background illustration for a Hindu temple event flyer.`,
    `Event context: ${input.title}.`,
    `Primary visual subject: ${input.subject}.`,
    `Use this exact color direction: ${PALETTES[input.palette]}.`,
    `Composition contract: ${LAYOUTS[input.layout]}`,
  ];
  if (input.description) details.push(`Event description for visual context only: ${input.description}.`);
  if (input.guidance) details.push(`Creative direction: ${input.guidance}.`);
  if (input.inspirationIds.length) {
    details.push(`Draw visual inspiration from: ${input.inspirationIds.map((id) => INSPIRATIONS[id]).join('; ')}. Do not copy text, logos, or distinctive protected artwork from references.`);
  }
  if (input.contentBlocks.length) {
    details.push(`The deterministic renderer will add these content blocks later: ${input.contentBlocks.join(', ')}.`);
  }
  if (input.scheduleItemCount) {
    details.push(`Reserve enough low-detail space for ${input.scheduleItemCount} schedule rows.`);
  }
  details.push(
    'The composition must be respectful, culturally appropriate, and suitable for a Hindu temple community.',
    'Reserve calm, uncluttered negative space for typography to be added later.',
    'Do not include any words, letters, numbers, captions, logos, watermarks, QR codes, signatures, or imitation writing.',
    'Do not render event details inside the image.',
  );
  return details.join(' ');
}

function imageSize(aspectRatio) {
  if (aspectRatio === 'landscape') return '1536x1024';
  if (aspectRatio === 'square') return '1024x1024';
  return '1024x1536';
}

async function requestArtwork(input, apiKey, fetchImpl) {
  const response = await fetchImpl('https://api.openai.com/v1/images/generations', {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${apiKey}`,
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      model: input.model,
      prompt: buildPrompt(input),
      size: imageSize(input.aspectRatio),
      n: 1,
    }),
    signal: AbortSignal.timeout(120000),
  });

  if (!response.ok) {
    const requestId = response.headers?.get?.('x-request-id') || '';
    const error = new Error(`OpenAI image request failed with status ${response.status}.`);
    error.status = response.status;
    error.requestId = requestId;
    throw error;
  }

  const result = await response.json();
  const imageBase64 = result?.data?.[0]?.b64_json;
  if (!imageBase64) throw new Error('OpenAI returned no image data.');
  return {
    imageDataUrl: `data:image/png;base64,${imageBase64}`,
    requestId: response.headers?.get?.('x-request-id') || '',
  };
}

async function createArtworkResponse({ body, env, fetchImpl, now }) {
  let input;
  try {
    input = validateRequest(body);
  } catch (error) {
    return jsonResponse(400, { error: error.message });
  }

  const apiKey = String(env.OPENAI_API_KEY || '').trim();
  if (!apiKey) {
    return jsonResponse(503, { error: 'Add OPENAI_API_KEY to the local .env file, then restart Flyer Studio.' });
  }

  const rateLimit = enforceRateLimit(now);
  if (rateLimit) return rateLimit;

  try {
    const result = await requestArtwork(input, apiKey, fetchImpl);
    return jsonResponse(200, result);
  } catch (error) {
    return jsonResponse(502, {
      error: 'The artwork provider could not complete this request.',
      requestId: error.requestId || undefined,
    });
  }
}

function resetRateLimits() {
  rateBuckets.clear();
}

module.exports = {
  buildPrompt,
  createArtworkResponse,
  imageSize,
  resetRateLimits,
  validateRequest,
};
