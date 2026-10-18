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
