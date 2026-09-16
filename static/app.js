const STORAGE_KEY = "flyer-studio-presets-v11";

const palettes = [
  { id: "maroon-gold", name: "Temple Maroon", note: "Default", colors: ["#2E1118", "#561824", "#C99435", "#F7E7C3"] },
  { id: "saffron-sunrise", name: "Saffron Sunrise", note: "Warm and celebratory", colors: ["#FFF2D8", "#A53D18", "#E8781A", "#D9A928"] },
  { id: "peacock-jewel", name: "Peacock Jewel", note: "Rich and ceremonial", colors: ["#082D35", "#0D5961", "#193B67", "#E2A83B"] },
  { id: "lotus-rose", name: "Lotus Rose", note: "Soft and welcoming", colors: ["#FBEAED", "#9D315B", "#CA5C73", "#D79B45"] },
  { id: "sandalwood", name: "Sandalwood", note: "Natural and traditional", colors: ["#E9D3AF", "#6F4728", "#A66A34", "#B88634"] },
  { id: "evening-aarti", name: "Evening Aarti", note: "Deep and luminous", colors: ["#17132D", "#34265E", "#6E3A76", "#F0B84A"] },
];

const layouts = [
  { id: "balanced", name: "Balanced", note: "Default", blocks: [[18, 9, 64, 28], [13, 44, 74, 15], [18, 66, 64, 24]] },
  { id: "hero-top", name: "Hero top", note: "Artwork leads", blocks: [[8, 8, 84, 37], [16, 51, 68, 12], [12, 70, 76, 20]] },
  { id: "hero-left", name: "Hero left", note: "Editorial split", blocks: [[7, 10, 40, 80], [54, 16, 38, 21], [54, 47, 38, 41]] },
  { id: "centered", name: "Centered", note: "Formal symmetry", blocks: [[25, 8, 50, 34], [17, 48, 66, 14], [22, 69, 56, 20]] },
  { id: "schedule-first", name: "Schedule first", note: "Program priority", blocks: [[8, 10, 53, 20], [69, 9, 23, 24], [8, 40, 84, 49]] },
];

const defaultState = {
  activeTab: "content",
  catalogVersion: null,
  presetId: "ganesh-utsav",
  flyerType: "event",
  content: {
    organizers: [{ name: "Redmond Hindu Temple & Culture Center" }],
    event: {
      title: "Ganesh Chaturthi",
      subtitle: "Sri Ganesha Puja & Celebration",
      category: "Devotional celebration",
      description: "Join us for an evening of devotion, prayer, and community celebration.",
    },
    occurrence: {
      dayLabel: "Monday",
      startDate: "2026-09-14",
      endDate: "",
      startTime: "18:00",
      endTime: "20:00",
      recurrence: "",
    },
    venue: {
      name: "Redmond Hindu Temple & Cultural Center",
      room: "",
      address: "18210 Redmond Way, Suite 300, Redmond, WA 98052",
      accessibility: "",
    },
    schedule: [
      { date: "", startTime: "18:00", endTime: "", title: "Sri Ganesha Puja", description: "" },
      { date: "", startTime: "19:00", endTime: "", title: "Rudra Abhishek", description: "" },
      { date: "", startTime: "19:30", endTime: "", title: "Aarti & Maha Prasad", description: "" },
    ],
    highlights: [],
    sponsorship: {
      mode: "none",
      heading: "Sponsored by",
      phone: "+1 (425) 766-3352",
      qrUrl: "https://link.clover.com/urlshortener/wbsJ3y",
    },
    sponsors: [{ name: "" }],
    contacts: [
      { type: "Phone", label: "Phone", value: "425-766-3352" },
      { type: "Website", label: "Website", value: "www.rhtcc.org" },
    ],
    callsToAction: [],
    footer: "",
  },
  visualSubject: "Lord Ganesha surrounded by marigolds and glowing diyas",
  palette: "maroon-gold",
  layout: "balanced",
  outputSize: "standard",
  includeLogo: true,
  compiledPrompt: "",
  promptHash: "",
  generatedPromptHash: "",
  imageDataUrl: "",
};

let state = loadState();
let compileTimer;
let compileSequence = 0;
let apiReady = false;
let isGenerating = false;
let catalog = null;

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function loadState() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return { ...clone(defaultState), ...(saved || {}), imageDataUrl: "" };
  } catch {
    return clone(defaultState);
  }
}

function getPath(path) {
  return path.split(".").reduce((value, key) => value?.[key], state);
}

function setPath(path, value) {
  const keys = path.split(".");
  let target = state;
  keys.slice(0, -1).forEach((key) => { target = target[key]; });
  target[keys.at(-1)] = value;
}

function persistState() {
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...state, imageDataUrl: "" }));
  $("#saveStatus").textContent = "Saved in this browser";
}

function payload() {
  return {
    content: state.content,
    flyerType: state.flyerType,
    visualSubject: state.visualSubject,
    palette: state.palette,
    layout: state.layout,
    outputSize: state.outputSize,
    includeLogo: state.includeLogo,
  };
}

function initialize() {
  renderRepeaters();
  bindStaticFields();
  buildPaletteChoices();
  buildLayoutChoices();
  buildOutputSizeChoices();
  bindTabs();
  $$("[data-add-row]").forEach((button) => button.addEventListener("click", () => addRow(button.dataset.addRow)));
  $("#randomPalette").addEventListener("click", () => chooseRandom("palette", palettes));
  $("#randomLayout").addEventListener("click", () => chooseRandom("layout", layouts));
  $("#generateButton").addEventListener("click", generateFlyer);
  $("#downloadButton").addEventListener("click", downloadFlyer);
  $("#newButton").addEventListener("click", resetFlyer);
  window.addEventListener("beforeunload", persistState);
  new ResizeObserver(fitPreview).observe($(".canvas-stage"));
  activateTab(state.activeTab);
  updateSelectionSummary();
  checkHealth();
  compilePrompt();
  fitPreview();
  loadCatalog();
}

async function loadCatalog() {
  const help = $("#catalogHelp");
  try {
    const response = await fetch("/api/flyer-catalog");
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The flyer catalog could not be loaded.");
    catalog = result;
    buildCatalogChoices();
  } catch (error) {
    help.textContent = error.message;
    help.classList.add("error");
  }
}

function buildCatalogChoices() {
  const presetSelect = $("#flyerPreset");
  presetSelect.replaceChildren(...catalog.presets.map((item) => option(item.id, item.name)));
  presetSelect.onchange = () => applyPreset(presetSelect.value);
  const needsInitialization = applyCatalogOrganization();
  const selectedPreset = catalog.presets.find((item) => item.id === state.presetId);
  if (needsInitialization || !selectedPreset) {
    applyPreset(catalog.defaultPresetId);
    return;
  }
  presetSelect.value = state.presetId;
  updateCatalogHelp();
}

function applyCatalogOrganization() {
  if (state.catalogVersion === catalog.version) return false;
  state.content.organizers = clone(catalog.organization.organizers);
  state.content.venue = clone(catalog.organization.venue);
  state.content.contacts = clone(catalog.organization.contacts);
  state.content.sponsorship = {
    ...state.content.sponsorship,
    ...clone(catalog.organization.sponsorship),
  };
  state.catalogVersion = catalog.version;
  return true;
}

function option(value, label) {
  const element = document.createElement("option");
  element.value = value;
  element.textContent = label;
  return element;
}

function applyPreset(id) {
  const preset = catalog.presets.find((item) => item.id === id);
  if (!preset) return;
  state.presetId = preset.id;
  state.flyerType = preset.flyerType;
  state.content.event = clone(preset.event);
  state.content.occurrence = clone(preset.occurrence);
  state.content.schedule = clone(preset.schedule);
  state.content.highlights = clone(preset.highlights || []);
  state.content.callsToAction = clone(preset.callsToAction || []);
  state.content.footer = preset.footer || "";
  state.content.sponsorship.mode = "none";
  state.visualSubject = preset.visualSubject;
  state.palette = preset.palette;
  state.layout = preset.layout;
  $("#flyerPreset").value = state.presetId;
  syncContentControls();
  buildPaletteChoices();
  buildLayoutChoices();
  updateSelectionSummary();
  updateCatalogHelp();
  promptInputChanged();
}

function syncContentControls() {
  renderRepeaters();
  $$("[data-field]").forEach((control) => {
    if (control.type === "checkbox") control.checked = Boolean(getPath(control.dataset.field));
    else control.value = getPath(control.dataset.field) || "";
  });
}

function updateCatalogHelp() {
  if (!catalog) return;
  const preset = catalog.presets.find((item) => item.id === state.presetId);
  $("#catalogHelp").textContent = preset?.description || "";
}

function bindStaticFields() {
  $$("[data-field]").forEach((control) => {
    if (control.type === "checkbox") control.checked = Boolean(getPath(control.dataset.field));
    else control.value = getPath(control.dataset.field) || "";
    control.addEventListener("input", () => {
      setPath(control.dataset.field, control.type === "checkbox" ? control.checked : control.value);
      if (control.dataset.field === "content.sponsorship.mode") renderSponsorship();
      promptInputChanged();
    });
  });
}

function bindTabs() {
  $$(".workflow-tab").forEach((tab) => tab.addEventListener("click", () => activateTab(tab.dataset.tab)));
}

function activateTab(tabName) {
  state.activeTab = tabName || "content";
  $$(".workflow-tab").forEach((tab) => tab.classList.toggle("active", tab.dataset.tab === state.activeTab));
  $$(".tab-panel").forEach((panel) => panel.classList.toggle("active", panel.dataset.panel === state.activeTab));
  persistState();
}

function createInput(label, value, onInput, options = {}) {
  const wrapper = document.createElement("label");
  wrapper.textContent = label;
  const control = document.createElement(options.multiline ? "textarea" : "input");
  control.value = value || "";
  control.maxLength = options.maxLength || 180;
  if (options.type) control.type = options.type;
  if (options.multiline) control.rows = options.rows || 2;
  if (options.placeholder) control.placeholder = options.placeholder;
  control.addEventListener("input", () => onInput(control.value));
  wrapper.append(control);
  return wrapper;
}

function removeButton(label, onClick, disabled = false) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = "row-remove";
  button.textContent = "×";
  button.title = label;
  button.setAttribute("aria-label", label);
  button.disabled = disabled;
  button.addEventListener("click", onClick);
  return button;
}

function renderRepeaters() {
  renderOrganizers();
  renderSchedule();
  renderSponsorship();
  renderSimpleRows("highlights", "#highlightRows", [
    ["Label", "label", {}], ["Value", "value", { multiline: true, maxLength: 180 }],
  ]);
  renderSimpleRows("sponsors", "#sponsorRows", [
    ["Sponsor name", "name", {}],
  ]);
  renderSimpleRows("contacts", "#contactRows", [
    ["Label", "label", {}], ["Value", "value", {}],
  ]);
  renderSimpleRows("callsToAction", "#actionRows", [
    ["Action", "label", { placeholder: "Register, donate, buy tickets…" }],
    ["Link / amount", "value", {}],
    ["Supporting note", "note", {}],
  ]);
}

function renderSponsorship() {
  const mode = state.content.sponsorship.mode;
  $("#openSponsorship").hidden = mode !== "open";
  $("#namedSponsorship").hidden = mode !== "named";
}

function renderOrganizers() {
  const container = $("#organizerRows");
  container.replaceChildren();
  const organizer = state.content.organizers[0];
  const row = document.createElement("div");
  row.className = "organizer-row";

  const logo = document.createElement("label");
  logo.className = "organizer-logo";
  const preview = document.createElement("img");
  preview.src = "/static/assets/logo.svg?v=36";
  preview.alt = "Redmond Hindu Temple & Culture Center logo";
  logo.append(preview);
  row.append(
    logo,
    createInput("Organizer name", organizer.name, (value) => updateRow("organizers", 0, "name", value)),
  );
  container.append(row);
}

function renderSchedule() {
  const container = $("#scheduleRows");
  container.replaceChildren();
  state.content.schedule.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "preset-row schedule-row";
    row.append(
      createInput("Activity", item.title, (value) => updateRow("schedule", index, "title", value)),
      createInput("Date", item.date, (value) => updateRow("schedule", index, "date", value), { type: "date" }),
      createInput("Starts", item.startTime, (value) => updateRow("schedule", index, "startTime", value), { type: "time" }),
      createInput("Ends", item.endTime, (value) => updateRow("schedule", index, "endTime", value), { type: "time" }),
      createInput("Details", item.description, (value) => updateRow("schedule", index, "description", value), { maxLength: 180 }),
      removeButton(
        "Remove program item",
        () => removeRow("schedule", index),
        state.content.schedule.length === 1 && flyerTypeRequiresSchedule(),
      ),
    );
    container.append(row);
  });
  if (!state.content.schedule.length) {
    const empty = document.createElement("p");
    empty.className = "catalog-help";
    empty.textContent = "No program is needed for this flyer type. Add an item if details become available.";
    container.append(empty);
  }
}

function renderSimpleRows(key, selector, fields) {
  const container = $(selector);
  container.replaceChildren();
  state.content[key].forEach((item, index) => {
    const row = document.createElement("div");
    row.className = `preset-row simple-row ${key}-row`;
    fields.forEach(([label, fieldName, options]) => {
      row.append(createInput(label, item[fieldName], (value) => updateRow(key, index, fieldName, value), options));
    });
    row.append(removeButton(`Remove ${key} item`, () => removeRow(key, index), key === "sponsors" && state.content[key].length === 1));
    container.append(row);
  });
}

function updateRow(key, index, fieldName, value) {
  state.content[key][index][fieldName] = value;
  promptInputChanged();
}

function addRow(key) {
  const defaults = {
    schedule: { date: "", startTime: "", endTime: "", title: "New program item", description: "" },
    highlights: { label: "Highlight", value: "" },
    sponsors: { name: "" },
    contacts: { type: "Phone", label: "Contact", value: "" },
    callsToAction: { label: "Register", value: "", note: "" },
  };
  const limits = { schedule: 20, highlights: 8, sponsors: 12, contacts: 8, callsToAction: 6 };
  if (state.content[key].length >= limits[key]) return;
  state.content[key].push(clone(defaults[key]));
  renderRepeaters();
  promptInputChanged();
}

function removeRow(key, index) {
  if (key === "schedule" && state.content[key].length === 1 && flyerTypeRequiresSchedule()) return;
  state.content[key].splice(index, 1);
  renderRepeaters();
  promptInputChanged();
}

function flyerTypeRequiresSchedule() {
  return state.flyerType === "recurring";
}

function buildPaletteChoices() {
  const grid = $("#paletteGrid");
  grid.replaceChildren();
  palettes.forEach((palette) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `choice-card${state.palette === palette.id ? " selected" : ""}`;
    const swatches = document.createElement("span");
    swatches.className = "swatches";
    palette.colors.forEach((color) => {
      const swatch = document.createElement("i");
      swatch.style.background = color;
      swatches.append(swatch);
    });
    const name = document.createElement("strong");
    name.textContent = palette.name;
    const note = document.createElement("small");
    note.textContent = palette.note;
    button.append(swatches, name, note);
    button.addEventListener("click", () => selectChoice("palette", palette.id));
    grid.append(button);
  });
}

function buildLayoutChoices() {
  const grid = $("#layoutGrid");
  grid.replaceChildren();
  layouts.forEach((layout) => {
    const button = document.createElement("button");
    button.type = "button";
    button.className = `choice-card${state.layout === layout.id ? " selected" : ""}`;
    const wire = document.createElement("span");
    wire.className = "layout-wire";
    layout.blocks.forEach(([x, y, width, height], index) => {
      const block = document.createElement("i");
      Object.assign(block.style, {
        left: `${x}%`, top: `${y}%`, width: `${width}%`, height: `${height}%`,
        opacity: String(1 - index * .18),
      });
      wire.append(block);
    });
    const name = document.createElement("strong");
    name.textContent = layout.name;
    const note = document.createElement("small");
    note.textContent = layout.note;
    button.append(wire, name, note);
    button.addEventListener("click", () => selectChoice("layout", layout.id));
    grid.append(button);
  });
}

function buildOutputSizeChoices() {
  $$(".canvas-size-option").forEach((option) => {
    option.classList.toggle("selected", option.dataset.outputSize === state.outputSize);
    option.onclick = () => selectChoice("outputSize", option.dataset.outputSize);
  });
  updateCanvasSize();
}

function selectChoice(kind, id) {
  if (state[kind] === id) return;
  state[kind] = id;
  if (kind === "palette") buildPaletteChoices();
  else if (kind === "layout") buildLayoutChoices();
  else buildOutputSizeChoices();
  updateSelectionSummary();
  promptInputChanged();
}

function chooseRandom(kind, choices) {
  const alternatives = choices.filter((choice) => choice.id !== state[kind]);
  selectChoice(kind, alternatives[Math.floor(Math.random() * alternatives.length)].id);
}

function updateSelectionSummary() {
  const palette = palettes.find((item) => item.id === state.palette) || palettes[0];
  const layout = layouts.find((item) => item.id === state.layout) || layouts[0];
  const output = state.outputSize === "large" ? "2112 × 2640" : "1088 × 1360";
  $("#selectionSummary").textContent = `${palette.name} · ${layout.name} · ${output} · ${state.content.schedule.length} program items`;
}

function updateCanvasSize() {
  const dimensions = state.outputSize === "large" ? "2112 × 2640" : "1088 × 1360";
  $("#generateStatus").textContent = `4:5 · ${dimensions} · High quality · PNG`;
}

function promptInputChanged() {
  state.imageDataUrl = "";
  state.generatedPromptHash = "";
  updateSelectionSummary();
  showImage();
  $("#saveStatus").textContent = "Saving...";
  clearTimeout(compileTimer);
  compileTimer = setTimeout(compilePrompt, 180);
}

async function compilePrompt() {
  const sequence = ++compileSequence;
  const promptState = $("#promptState");
  promptState.className = "status-pill";
  promptState.textContent = "Building";
  $("#generateButton").disabled = true;
  try {
    const response = await fetch("/api/build-prompt", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()),
    });
    const result = await response.json();
    if (sequence !== compileSequence) return;
    if (!response.ok) throw new Error(result.error || "The prompt could not be built.");
    state.compiledPrompt = result.prompt;
    state.promptHash = result.promptHash;
    $("#compiledPrompt").textContent = result.prompt;
    $("#promptHash").textContent = shortHash(result.promptHash);
    $("#promptVersion").textContent = result.promptVersion;
    promptState.className = "status-pill ready";
    promptState.textContent = "Ready";
    $("#generateButton").disabled = !apiReady;
    persistState();
  } catch (error) {
    if (sequence !== compileSequence) return;
    state.compiledPrompt = "";
    state.promptHash = "";
    $("#compiledPrompt").textContent = error.message;
    $("#promptHash").textContent = "—";
    promptState.className = "status-pill error";
    promptState.textContent = "Needs input";
    $("#generateButton").disabled = true;
    persistState();
  }
}

async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    const result = await response.json();
    apiReady = Boolean(result.openAiConfigured);
    $("#apiDot").className = apiReady ? "ready" : "error";
    $("#apiStatus").textContent = apiReady ? "API key ready" : "API key needed";
    $("#modelSummary").textContent = `${result.model} · ${result.quality} · ${result.size}`;
    $("#promptVersion").textContent = result.promptVersion;
    $("#generateButton").disabled = !apiReady || !state.promptHash;
    if (!apiReady) setGenerationStatus("Add OPENAI_API_KEY to the repository-root .env file.", "error");
  } catch {
    apiReady = false;
    $("#apiDot").className = "error";
    $("#apiStatus").textContent = "Server unavailable";
    $("#generateButton").disabled = true;
    setGenerationStatus("The local Flyer Studio server is unavailable.", "error");
  }
}

async function generateFlyer() {
  if (!state.compiledPrompt || !apiReady) return;
  const button = $("#generateButton");
  button.disabled = true;
  button.textContent = "Generating…";
  setLoading(true);
  setGenerationStatus("Creating a high-quality flyer. A new prompt makes one paid request.", "");
  try {
    const response = await fetch("/api/generate-flyer", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload()),
    });
    const result = await response.json();
    if (!response.ok) throw new Error(result.error || "The flyer could not be generated.");
    state.compiledPrompt = result.prompt;
    state.promptHash = result.promptHash;
    state.generatedPromptHash = result.promptHash;
    state.imageDataUrl = result.imageDataUrl;
    $("#modelSummary").textContent = `${result.model} · ${result.quality} · ${result.size}`;
    $("#compiledPrompt").textContent = result.prompt;
    $("#promptHash").textContent = shortHash(result.promptHash);
    setGenerationStatus(result.cached ? "Loaded the saved flyer for this exact prompt." : "Flyer generated and saved for consistent reuse.", "success");
    persistState();
  } catch (error) {
    setGenerationStatus(error.message, "error");
  } finally {
    button.textContent = "Generate flyer";
    button.disabled = !apiReady || !state.promptHash;
    setLoading(false);
  }
}

function showImage() {
  const image = $("#generatedFlyer");
  const hasCurrentImage = Boolean(state.imageDataUrl && state.generatedPromptHash === state.promptHash);
  image.classList.toggle("visible", hasCurrentImage && !isGenerating);
  $("#emptyPreview").hidden = hasCurrentImage || isGenerating;
  $("#loadingPreview").hidden = !isGenerating;
  image.src = hasCurrentImage ? state.imageDataUrl : "";
  $("#downloadButton").disabled = !hasCurrentImage || isGenerating;
  $("#previewStatus").textContent = isGenerating ? "Generating at high quality…" : hasCurrentImage ? `Prompt ${shortHash(state.promptHash)}` : "Waiting for generation";
}

function setLoading(value) {
  isGenerating = value;
  showImage();
}

function downloadFlyer() {
  if (!state.imageDataUrl) return;
  const link = document.createElement("a");
  link.href = state.imageDataUrl;
  link.download = `flyer-${shortHash(state.promptHash)}.png`;
  link.click();
}

function resetFlyer() {
  if (!window.confirm("Start over with the default flyer preset?")) return;
  localStorage.removeItem(STORAGE_KEY);
  state = clone(defaultState);
  syncContentControls();
  if (catalog) buildCatalogChoices();
  buildPaletteChoices();
  buildLayoutChoices();
  buildOutputSizeChoices();
  updateSelectionSummary();
  activateTab("content");
  showImage();
  compilePrompt();
}

function fitPreview() {
  const stage = $(".canvas-stage");
  const frame = $(".flyer-frame");
  if (!stage || !frame) return;
  const ratio = 4 / 5;
  const availableWidth = Math.max(180, stage.clientWidth - 72);
  const availableHeight = Math.max(270, stage.clientHeight - 36);
  let width = availableWidth;
  let height = width / ratio;
  if (height > availableHeight) {
    height = availableHeight;
    width = height * ratio;
  }
  frame.style.width = `${width}px`;
  frame.style.height = `${height}px`;
}

function setGenerationStatus(message, type) {
  const status = $("#generateStatus");
  status.className = `generation-status${type ? ` ${type}` : ""}`;
  status.textContent = message;
}

function shortHash(hash) {
  return hash ? hash.slice(0, 12) : "—";
}

document.addEventListener("DOMContentLoaded", initialize);
