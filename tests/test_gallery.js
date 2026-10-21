const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const root = path.resolve(__dirname, "..");
const source = fs.readFileSync(path.join(root, "static", "app.js"), "utf8");
const functionSource = source.slice(source.indexOf("function createGalleryCombinations()"), source.indexOf("function waitForRetry("));
const preset = JSON.parse(fs.readFileSync(path.join(root, "data", "presets", "raas-garba-dandiya-night.json"), "utf8"));

test("Generate 6 uses the Garba JSON layouts and palettes exactly", () => {
  const context = vm.createContext({ state: { sampleCombinations: preset.generationSamples } });
  const result = vm.runInContext(`${functionSource}\ncreateGalleryCombinations()`, context);
  assert.deepEqual(JSON.parse(JSON.stringify(result)), preset.generationSamples.map(sample => ({ ...sample, status: "loading" })));
  assert.ok(result.every(sample => ["balanced", "centered", "hero-top"].includes(sample.layout)));
});

test("other presets keep the randomized gallery behavior", () => {
  const context = vm.createContext({
    state: {}, GALLERY_SAMPLE_COUNT: 6,
    shuffle: items => [...items],
    palettes: preset.generationSamples.map(sample => ({ id: sample.palette })),
    layouts: [{ id: "balanced" }, { id: "hero-left" }],
  });
  const result = vm.runInContext(`${functionSource}\ncreateGalleryCombinations()`, context);
  assert.equal(result.length, 6);
  assert.ok(result.some(sample => sample.layout === "hero-left"));
});

test("revised Garba vendor tiers and assets survive preset selection without leaking to other presets", () => {
  const revised = JSON.parse(fs.readFileSync(path.join(root, "data", "presets", "raas-garba-revised.json"), "utf8"));
  const vendors = [{ name: "Approved Business", tier: "platinum", logo: "business-logo.png", image: "business-photo.jpg" }];
  const context = vm.createContext({
    state: { content: {} },
    catalog: { presets: [{ ...revised, vendors }, preset], organization: { sponsorship: {}, contacts: [], venue: {} } },
    clone: value => JSON.parse(JSON.stringify(value)),
    $: () => ({}),
    removeSponsoredPhoneContact() {},
    syncContentControls() {},
    renderOccurrenceControls() {},
    buildPaletteChoices() {},
    buildLayoutChoices() {},
    buildOutputSizeChoices() {},
    updateSelectionSummary() {},
    updateCatalogHelp() {},
    promptInputChanged() {},
  });
  const applyPresetSource = source.slice(source.indexOf("function applyPreset("), source.indexOf("function syncContentControls("));
  vm.runInContext(`${applyPresetSource}\napplyPreset("raas-garba-revised")`, context);
  assert.deepEqual(JSON.parse(JSON.stringify(context.state.content.vendors)), vendors);
  assert.deepEqual(JSON.parse(JSON.stringify(context.state.content.contacts)), revised.contacts);
  assert.equal(context.state.content.organicComposition, true);
  assert.equal(context.state.content.qrCodeScale, 1.2);
  assert.equal(context.state.content.organizerLogoScale, 0.8);
  assert.equal(context.state.outputSize, "large");
  assert.equal(context.state.content.registration.enclosed, true);
  assert.equal(context.state.content.vendorRegistration.enclosed, true);
  assert.equal(context.state.content.sponsorship.includeVendors, true);
  assert.equal(context.state.content.sponsorship.mainSponsorLabel, "");
  assert.equal(context.state.content.sponsorship.heading, "Sponsored By");
  assert.equal(context.state.content.sponsorship.preserveArtwork, false);
  assert.equal(context.state.content.sponsorship.preserveBrandAssets, true);
  assert.equal(context.state.content.sponsorship.useCompleteArtwork, true);
  assert.equal(context.state.content.sponsorship.equalSponsorProminence, true);
  assert.equal(context.state.content.sponsorship.surroundMainSponsors, false);
  assert.deepEqual(JSON.parse(JSON.stringify(context.state.content.sponsors)), revised.sponsors);
  vm.runInContext('state.content.vendors[0].name = "Edited business"', context);
  assert.equal(vendors[0].name, "Approved Business");
  vm.runInContext('applyPreset("raas-garba-dandiya-night")', context);
  assert.deepEqual(JSON.parse(JSON.stringify(context.state.content.vendors)), []);
  assert.equal(context.state.content.organicComposition, false);
  assert.equal(context.state.content.qrCodeScale, 1);
  assert.equal(context.state.content.organizerLogoScale, 1);
  assert.equal(context.state.content.sponsorship.mainSponsorLabel, "");
  assert.equal(context.state.content.sponsorship.preserveArtwork, false);
  assert.equal(context.state.content.sponsorship.preserveBrandAssets, false);
  assert.equal(context.state.content.sponsorship.useCompleteArtwork, false);
  assert.equal(context.state.content.sponsorship.equalSponsorProminence, false);
  assert.equal(context.state.content.sponsorship.surroundMainSponsors, false);
  assert.equal(context.state.outputSize, "large");
});

test("Generate 6 sends the selected high resolution for every configured sample", async () => {
  const revised = JSON.parse(fs.readFileSync(path.join(root, "data", "presets", "raas-garba-revised.json"), "utf8"));
  const requests = [];
  const context = vm.createContext({
    state: { compiledPrompt: "ready", promptHash: "hash", outputSize: revised.outputSize },
    apiReady: true, isGeneratingGallery: false, gallerySequence: 0, gallerySamples: [],
    galleryAbortController: null, isViewingGallerySelection: false,
    GALLERY_SAMPLE_COUNT: 6, GALLERY_CONCURRENCY: 1, AbortController,
    clearGallery() {},
    createGalleryCombinations: () => revised.generationSamples.map(sample => ({ ...sample, status: "loading" })),
    payload: overrides => ({ outputSize: revised.outputSize, ...overrides }),
    requestFlyer: async request => { requests.push(request); return { size: "2112x2640" }; },
    $: () => ({}), setGenerationStatus() {}, renderGallery() {}, showImage() {},
  });
  const gallerySource = source.slice(source.indexOf("async function generateGallery("), source.indexOf("function renderGallery("));
  await vm.runInContext(`${gallerySource}\ngenerateGallery()`, context);
  assert.deepEqual(requests, revised.generationSamples.map(sample => ({ outputSize: "large", ...sample })));
  assert.equal(context.gallerySamples.filter(sample => sample.status === "success").length, 6);
});

test("generation shows non-retryable quota errors without waiting or retrying", async () => {
  let calls = 0;
  const context = vm.createContext({
    RATE_LIMIT_RETRIES: 1,
    fetch: async () => {
      calls += 1;
      return {
        ok: false,
        status: 429,
        json: async () => ({ error: "Check the API project's credit balance.", retryable: false }),
      };
    },
    waitForRetry: () => { throw new Error("Quota exhaustion must not be retried"); },
  });
  const requestSource = source.slice(source.indexOf("async function requestFlyer("), source.indexOf("async function generateGallery("));
  await assert.rejects(
    vm.runInContext(`${requestSource}\nrequestFlyer({})`, context),
    { message: "Check the API project's credit balance." },
  );
  assert.equal(calls, 1);
});
