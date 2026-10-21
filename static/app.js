const STORAGE_KEY = "flyer-studio-presets-v14";
const GALLERY_SAMPLE_COUNT = 6;
const GALLERY_CONCURRENCY = 1;
const RATE_LIMIT_RETRIES = 1;

const paletteCatalog = [
  { id: "maroon-gold", name: "Temple Maroon", note: "Default", colors: ["#2E1118", "#561824", "#C99435", "#F7E7C3"] },
  { id: "saffron-sunrise", name: "Saffron Sunrise", note: "Warm and celebratory", colors: ["#FFF2D8", "#A53D18", "#E8781A", "#D9A928"] },
  { id: "peacock-jewel", name: "Peacock Jewel", note: "Balanced and ceremonial", colors: ["#F4E7C5", "#075E62", "#174A7E", "#D6A735"] },
  { id: "lotus-rose", name: "Lotus Rose", note: "Soft and welcoming", colors: ["#FBEAED", "#9D315B", "#CA5C73", "#D79B45"] },
  { id: "sandalwood", name: "Sandalwood", note: "Natural and traditional", colors: ["#E9D3AF", "#6F4728", "#A66A34", "#B88634"] },
  { id: "evening-aarti", name: "Evening Aarti", note: "Sacred and luminous", colors: ["#FFF0CE", "#22264B", "#B74827", "#E9A62A"] },
  { id: "kumkum-marigold", name: "Kumkum Marigold", note: "Warm festival energy", colors: ["#FFF2D2", "#9E2635", "#E8791A", "#C99A2E"] },
  { id: "temple-jade", name: "Temple Jade", note: "Cool and devotional", colors: ["#F3E8C8", "#185B4B", "#36765C", "#C39A3B"] },
  { id: "navratri-orange", name: "Temple Orange", note: "Bright and auspicious", colors: ["#F47C20", "#FFF3E0", "#8B2E16", "#D6A735"] },
  { id: "navratri-white", name: "Navratri White", note: "2026 Day 2", colors: ["#FFFCF2", "#4A4640", "#E8E3D9", "#C8A45D"] },
  { id: "navratri-red", name: "Festival Red", note: "Bold and devotional", colors: ["#A61B2B", "#FFF0E3", "#D64545", "#D6A735"] },
  { id: "navratri-royal-blue", name: "Navratri Royal Blue", note: "2026 Day 4", colors: ["#183E8F", "#FFF4D8", "#4169E1", "#D6A735"] },
  { id: "navratri-yellow", name: "Auspicious Yellow", note: "Radiant and welcoming", colors: ["#F4C430", "#FFF8D8", "#7A4E00", "#E7861A"] },
  { id: "navratri-green", name: "Navratri Green", note: "2026 Day 6", colors: ["#2E7D32", "#FFF3D6", "#66A044", "#D6A735"] },
  { id: "navratri-grey", name: "Navratri Grey", note: "2026 Day 7", colors: ["#5F6368", "#FFF4E3", "#90959B", "#B83232"] },
  { id: "navratri-purple", name: "Navratri Purple", note: "2026 Day 8", colors: ["#6A2C91", "#FFF0E3", "#9C5BB5", "#D6A735"] },
  { id: "navratri-peacock-green", name: "Navratri Peacock Green", note: "2026 Day 9", colors: ["#006D67", "#FFF4D8", "#009688", "#D6A735"] },
];

const generalPaletteIds = new Set([
  "maroon-gold",
  "saffron-sunrise",
  "navratri-orange",
  "navratri-yellow",
  "navratri-red",
  "lotus-rose",
  "kumkum-marigold",
  "sandalwood",
]);
const palettes = paletteCatalog.filter((palette) => generalPaletteIds.has(palette.id));

function paletteById(id) {
  return paletteCatalog.find((palette) => palette.id === id) || palettes[0];
}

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
      { date: "", startTime: "18:00", endTime: "", title: "Sri Ganesha Puja", section: "", devotion: "", description: "" },
      { date: "", startTime: "19:00", endTime: "", title: "Rudra Abhishek", section: "", devotion: "", description: "" },
      { date: "", startTime: "19:30", endTime: "", title: "Aarti & Maha Prasad", section: "", devotion: "", description: "" },
    ],
    dayDetails: [],
    eventFeatures: [],
    registration: {
      enabled: false,
      enclosed: false,
      heading: "Attendee registration",
      url: "",
      details: "",
    },
    registrationFees: [],
    vendorRegistration: {
      enabled: false,
      enclosed: false,
      heading: "Diwali Bazaar vendors",
      url: "",
      details: "",
    },
    activities: [],
    vendors: [],
    highlights: [],
    sponsorship: {
      mode: "open",
      includeVendors: false,
      mainSponsorLabel: "",
      preserveArtwork: false,
      preserveBrandAssets: false,
      useCompleteArtwork: false,
      equalSponsorProminence: false,
      surroundMainSponsors: false,
      heading: "Sponsored by",
      phone: "+1 (425) 766-3352",
      qrUrl: "https://link.clover.com/urlshortener/wbsJ3y",
    },
    sponsors: [{ name: "" }],
    contacts: [
      { type: "Website", label: "Website", value: "www.rhtcc.org" },
      { type: "Email", label: "Email", value: "rhtccinfo@gmail.com" },
    ],
    callsToAction: [],
    footer: "",
    includeDetailsInFooter: false,
    contactsInFootnote: false,
    organicComposition: false,
    qrCodeScale: 1,
    organizerLogoScale: 1,
  },
  visualSubject: "Lord Ganesha surrounded by marigolds and glowing diyas",
  palette: "maroon-gold",
  layout: "balanced",
  outputSize: "standard",
  includeLogo: true,
  sampleCombinations: [],
  compiledPrompt: "",
  promptHash: "",
  generatedPromptHash: "",
  imageDataUrl: "",
  imageUrl: "",
};

let state = loadState();
let compileTimer;
let compileSequence = 0;
let apiReady = false;
let isGenerating = false;
let isGeneratingGallery = false;
let catalog = null;
let gallerySamples = [];
let gallerySequence = 0;
let galleryAbortController = null;
let isViewingGallerySelection = false;

const $ = (selector) => document.querySelector(selector);
const $$ = (selector) => [...document.querySelectorAll(selector)];

function clone(value) {
  return JSON.parse(JSON.stringify(value));
}

function loadState() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY));
    return { ...clone(defaultState), ...(saved || {}), imageDataUrl: "", imageUrl: "" };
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
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ ...state, imageDataUrl: "", imageUrl: "" }));
  $("#saveStatus").textContent = "Saved in this browser";
}

function payload(overrides = {}) {
  return {
    content: state.content,
    flyerType: state.flyerType,
    visualSubject: state.visualSubject,
    palette: state.palette,
    layout: state.layout,
    outputSize: state.outputSize,
    includeLogo: state.includeLogo,
    ...overrides,
  };
}

function initialize() {
  renderRepeaters();
  bindStaticFields();
  bindOccurrenceControls();
  buildPaletteChoices();
  buildLayoutChoices();
  buildOutputSizeChoices();
  bindTabs();
  $$("[data-add-row]").forEach((button) => button.addEventListener("click", () => addRow(button.dataset.addRow)));
  $("#randomPalette").addEventListener("click", () => chooseRandom("palette", palettes));
  $("#randomLayout").addEventListener("click", () => chooseRandom("layout", layouts));
  $("#generateButton").addEventListener("click", () => generateFlyer(false));
  $("#regenerateButton").addEventListener("click", regenerateFresh);
  $("#generateGalleryButton").addEventListener("click", generateGallery);
  $("#galleryBackButton").addEventListener("click", showGallerySamples);
  $("#downloadButton").addEventListener("click", downloadFlyer);
  $("#clearSavedEditsButton").addEventListener("click", clearSavedEdits);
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
  const datedPresets = catalog.presets.filter((item) => ["event", "multi-day"].includes(item.flyerType));
  const recurringPresets = catalog.presets.filter((item) => item.flyerType === "recurring");
  const informationPresets = catalog.presets.filter((item) => item.flyerType === "information");
  presetSelect.replaceChildren(
    presetGroup("Events & Festivals", datedPresets),
    presetGroup("Recurring Programs", recurringPresets),
    presetGroup("Temple Notices", informationPresets),
  );
  presetSelect.onchange = () => applyPreset(presetSelect.value);
  const needsInitialization = applyCatalogOrganization();
  const selectedPreset = catalog.presets.find((item) => item.id === state.presetId);
  if (needsInitialization || !selectedPreset) {
    applyPreset(selectedPreset?.id || catalog.defaultPresetId);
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

function presetGroup(label, presets) {
  const group = document.createElement("optgroup");
  group.label = label;
  group.append(...presets.map((item) => option(item.id, presetLabel(item))));
  return group;
}

function presetLabel(preset) {
  const startDate = preset.occurrence.startDate;
  if (!startDate) return preset.name;
  const endDate = preset.occurrence.endDate;
  const datePrefix = endDate && endDate !== startDate
    ? `${startDate} to ${endDate}`
    : startDate;
  return `${datePrefix} — ${preset.name}`;
}

function isPhoneContact(contact, sponsorshipPhone) {
  const descriptor = `${contact.type || ""} ${contact.label || ""}`.toLocaleLowerCase();
  const contactDigits = String(contact.value || "").replace(/\D/g, "");
  const sponsorshipDigits = String(sponsorshipPhone || "").replace(/\D/g, "");
  return descriptor.includes("phone")
    || Boolean(contactDigits && sponsorshipDigits && contactDigits === sponsorshipDigits);
}

function removeSponsoredPhoneContact() {
  if (state.content.sponsorship.mode !== "open") return;
  state.content.contacts = state.content.contacts.filter(
    (contact) => !isPhoneContact(contact, state.content.sponsorship.phone),
  );
}

function applyPreset(id) {
  const preset = catalog.presets.find((item) => item.id === id);
  if (!preset) return;
  state.presetId = preset.id;
  state.flyerType = preset.flyerType;
  state.content.event = clone(preset.event);
  state.content.occurrence = clone(preset.occurrence);
  state.content.schedule = clone(preset.schedule);
  state.content.dayDetails = clone(preset.dayDetails || []);
  state.content.eventFeatures = clone(preset.eventFeatures || []);
  state.content.registration = clone(preset.registration || defaultState.content.registration);
  state.content.registrationFees = clone(preset.registrationFees || []);
  state.content.vendorRegistration = clone(preset.vendorRegistration || defaultState.content.vendorRegistration);
  state.content.activities = clone(preset.activities || []);
  state.content.vendors = clone(preset.vendors || []);
  state.content.highlights = clone(preset.highlights || []);
  state.content.venue = clone(preset.venue || catalog.organization.venue);
  state.content.contacts = clone(preset.contacts || catalog.organization.contacts);
  state.content.callsToAction = clone(preset.callsToAction || []);
  state.content.footer = preset.footer || "";
  state.content.includeDetailsInFooter = Boolean(preset.includeDetailsInFooter);
  state.content.contactsInFootnote = Boolean(preset.contactsInFootnote);
  state.content.organicComposition = Boolean(preset.organicComposition);
  state.content.qrCodeScale = preset.qrCodeScale ?? 1;
  state.content.organizerLogoScale = preset.organizerLogoScale ?? 1;
  const presetSponsorship = clone(preset.sponsorship || {});
  state.content.sponsorship = {
    ...clone(catalog.organization.sponsorship),
    mainSponsorLabel: "",
    preserveArtwork: false,
    preserveBrandAssets: false,
    useCompleteArtwork: false,
    equalSponsorProminence: false,
    surroundMainSponsors: false,
    ...presetSponsorship,
    mode: presetSponsorship.mode || catalog.organization.sponsorship.mode || "open",
  };
  state.content.sponsors = clone(preset.sponsors || [{ name: "" }]);
  removeSponsoredPhoneContact();
  state.visualSubject = preset.visualSubject;
  state.palette = preset.palette;
  state.layout = preset.layout;
  if (preset.outputSize) state.outputSize = preset.outputSize;
  state.sampleCombinations = clone(preset.generationSamples || []);
  $("#flyerPreset").value = state.presetId;
  syncContentControls();
  renderOccurrenceControls();
  buildPaletteChoices();
  buildLayoutChoices();
  buildOutputSizeChoices();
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

function bindOccurrenceControls() {
  const toggle = $("#specificOccurrenceToggle");
  toggle.addEventListener("input", () => {
    if (!toggle.checked) {
      state.content.occurrence.startDate = "";
      state.content.occurrence.endDate = "";
      $('[data-field="content.occurrence.startDate"]').value = "";
      $('[data-field="content.occurrence.endDate"]').value = "";
    }
    renderOccurrenceControls(toggle.checked);
    if (toggle.checked) $('[data-field="content.occurrence.startDate"]').focus();
    promptInputChanged();
  });
  renderOccurrenceControls();
}

function renderOccurrenceControls(specificOccurrenceEnabled = Boolean(state.content.occurrence.startDate)) {
  const isRecurring = state.flyerType === "recurring";
  $("#specificOccurrenceOption").hidden = !isRecurring;
  $("#specificOccurrenceToggle").checked = specificOccurrenceEnabled;
  $("#startDateField").hidden = isRecurring && !specificOccurrenceEnabled;
  $("#startDateLabel").textContent = isRecurring ? "Occurrence date" : "Start date";
  $("#endDateField").hidden = isRecurring;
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
      setPath(control.dataset.field, control.type === "checkbox" ? control.checked
        : control.type === "number" ? control.valueAsNumber : control.value);
      if (control.dataset.field === "content.sponsorship.mode") {
        removeSponsoredPhoneContact();
        renderSponsorship();
        renderContacts();
      }
      if (control.dataset.field === "content.sponsorship.qrUrl") {
        updateQrPreview("sponsorshipQr", control.value, state.content.sponsorship.mode === "open");
      }
      if (control.dataset.field === "content.registration.url") {
        updateQrPreview("attendeeRegistrationQr", control.value, state.content.registration.enabled);
      }
      if (control.dataset.field === "content.vendorRegistration.url") {
        updateQrPreview("vendorRegistrationQr", control.value, state.content.vendorRegistration.enabled);
      }
      if (
        control.dataset.field === "content.registration.enabled"
        || control.dataset.field === "content.vendorRegistration.enabled"
      ) {
        renderRegistration();
      }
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
  renderDayDetails();
  renderSimpleRows("eventFeatures", "#eventFeatureRows", [
    ["Group", "section", { placeholder: "Ticket pricing, Prizes, Bazaar…" }],
    ["Feature", "title", {}],
    ["Details", "details", { multiline: true, maxLength: 180 }],
  ]);
  renderSimpleRows("registrationFees", "#registrationFeeRows", [
    ["Fee or attendee", "name", { placeholder: "Adult early bird" }],
    ["Price", "price", { placeholder: "$11" }],
    ["Eligibility or note", "details", { maxLength: 140 }],
  ]);
  renderSimpleRows("activities", "#activityRows", [
    ["Activity", "title", { placeholder: "Photo booth" }],
    ["Publicity copy", "details", { multiline: true, maxLength: 180 }],
  ]);
  renderRegistration();
  renderVendors();
  renderSponsorship();
  renderSimpleRows("highlights", "#highlightRows", [
    ["Label", "label", {}], ["Value", "value", { multiline: true, maxLength: 180 }],
  ]);
  renderSimpleRows("sponsors", "#sponsorRows", [
    ["Sponsor name", "name", {}],
    ["Logo filename", "logo", { placeholder: "Optional approved logo from sponsor assets", maxLength: 100 }],
  ]);
  renderContacts();
  renderSimpleRows("callsToAction", "#actionRows", [
    ["Action", "label", { placeholder: "Register, donate, buy tickets…" }],
    ["Link / amount", "value", {}],
    ["Supporting note", "note", {}],
  ]);
}

function renderDayDetails() {
  const section = $("#dayDetailsSection");
  const container = $("#dayDetailRows");
  section.hidden = state.flyerType !== "multi-day";
  container.replaceChildren();
  state.content.dayDetails ||= [];
  state.content.dayDetails.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "preset-row day-detail-row";
    row.append(
      createInput("Day", item.day, (value) => updateRow("dayDetails", index, "day", value), { maxLength: 40 }),
      createInput("Divine form", item.divineForm, (value) => updateRow("dayDetails", index, "divineForm", value), { maxLength: 100 }),
      createInput("Spiritual significance", item.significance, (value) => updateRow("dayDetails", index, "significance", value), { multiline: true, maxLength: 180 }),
      createInput("Important observance", item.observance, (value) => updateRow("dayDetails", index, "observance", value), { multiline: true, maxLength: 180 }),
      removeButton("Remove day detail", () => removeRow("dayDetails", index)),
    );
    container.append(row);
  });
  if (!state.content.dayDetails.length) {
    const empty = document.createElement("p");
    empty.className = "catalog-help";
    empty.textContent = "Add optional rows for each day's divine form, significance, or special observance.";
    container.append(empty);
  }
}

function renderContacts() {
  renderSimpleRows("contacts", "#contactRows", [
    ["Label", "label", {}], ["Value", "value", {}],
  ]);
}

function renderVendors() {
  state.content.vendors ||= [];
  const container = $("#vendorRows");
  container.replaceChildren();
  state.content.vendors.forEach((item, index) => {
    const row = document.createElement("div");
    row.className = "preset-row simple-row vendors-row";
    const tierLabel = document.createElement("label");
    tierLabel.textContent = "Vendor tier";
    const tier = document.createElement("select");
    [["standard", "Vendor"], ["platinum", "Platinum Vendor"]].forEach(([value, label]) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = label;
      tier.append(option);
    });
    tier.value = item.tier || "standard";
    tier.addEventListener("input", () => updateRow("vendors", index, "tier", tier.value));
    tierLabel.append(tier);
    row.append(
      createInput("Business name", item.name, value => updateRow("vendors", index, "name", value), { maxLength: 60 }),
      tierLabel,
      createInput("Logo filename", item.logo, value => updateRow("vendors", index, "logo", value), { maxLength: 100, placeholder: "business-logo.png" }),
      createInput("Photo filename (optional)", item.image, value => updateRow("vendors", index, "image", value), { maxLength: 100, placeholder: "business-photo.jpg" }),
      removeButton("Remove vendor", () => removeRow("vendors", index)),
    );
    container.append(row);
  });
}

function renderSponsorship() {
  const mode = state.content.sponsorship.mode;
  $("#openSponsorship").hidden = mode !== "open";
  $("#namedSponsorship").hidden = mode !== "named";
  updateQrPreview("sponsorshipQr", state.content.sponsorship.qrUrl, mode === "open");
}

function updateQrPreview(id, url, enabled = true) {
  const preview = $(`#${id}`);
  const valid = enabled && /^https:\/\/[^/]+/i.test(url || "");
  preview.hidden = !valid;
  if (valid) preview.src = `/api/qr-code?url=${encodeURIComponent(url)}`;
}

function renderRegistration() {
  state.content.registration ||= clone(defaultState.content.registration);
  state.content.registrationFees ||= [];
  state.content.vendorRegistration ||= clone(defaultState.content.vendorRegistration);
  state.content.activities ||= [];
  updateQrPreview(
    "attendeeRegistrationQr",
    state.content.registration.url,
    state.content.registration.enabled,
  );
  updateQrPreview(
    "vendorRegistrationQr",
    state.content.vendorRegistration.url,
    state.content.vendorRegistration.enabled,
  );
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
  preview.src = "/static/assets/orig-rhtcc-logo.jpg";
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
      createInput("Program section", item.section, (value) => updateRow("schedule", index, "section", value), { maxLength: 80, placeholder: "Daily Program" }),
      createInput(state.flyerType === "multi-day" ? "Special date" : "Date", item.date, (value) => updateRow("schedule", index, "date", value), { type: "date" }),
      createInput("Starts", item.startTime, (value) => updateRow("schedule", index, "startTime", value), { type: "time" }),
      createInput("Ends", item.endTime, (value) => updateRow("schedule", index, "endTime", value), { type: "time" }),
      createInput("Devotion / deity", item.devotion, (value) => updateRow("schedule", index, "devotion", value), { maxLength: 100 }),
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
    empty.textContent = state.flyerType === "multi-day"
      ? "This date-range announcement has no ceremonies yet. Add an undated item for an everyday ceremony or choose a date for a special ceremony."
      : "No program is needed for this flyer type. Add an item if details become available.";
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
    schedule: { date: "", startTime: "", endTime: "", title: "New program item", section: "", devotion: "", description: "" },
    dayDetails: { day: "Day 1", divineForm: "", significance: "", observance: "" },
    eventFeatures: { section: "Event attractions", title: "Feature", details: "" },
    registrationFees: { name: "Adult", price: "", details: "" },
    activities: { title: "Activity", details: "" },
    vendors: { name: "", tier: "standard", logo: "", image: "" },
    highlights: { label: "Highlight", value: "" },
    sponsors: { name: "", logo: "" },
    contacts: { type: "Other", label: "Contact", value: "" },
    callsToAction: { label: "Register", value: "", note: "" },
  };
  const limits = {
    schedule: 20,
    dayDetails: 16,
    eventFeatures: 24,
    registrationFees: 12,
    activities: 16,
    vendors: 12,
    highlights: 8,
    sponsors: 12,
    contacts: 8,
    callsToAction: 6,
  };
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
  const activePalette = paletteById(state.palette);
  const visiblePalettes = generalPaletteIds.has(activePalette.id)
    ? palettes
    : [activePalette, ...palettes.slice(0, 7)];
  visiblePalettes.forEach((palette) => {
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
    note.textContent = generalPaletteIds.has(palette.id)
      ? palette.note
      : `Preset-specific · ${palette.note}`;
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
  const palette = paletteById(state.palette);
  const layout = layouts.find((item) => item.id === state.layout) || layouts[0];
  const output = state.outputSize === "large" ? "2112 × 2640" : "1088 × 1360";
  $("#selectionSummary").textContent = `${palette.name} · ${layout.name} · ${output} · ${state.content.schedule.length} program items`;
}

function updateCanvasSize() {
  const dimensions = state.outputSize === "large" ? "2112 × 2640" : "1088 × 1360";
  $("#generateStatus").textContent = `4:5 · ${dimensions} · High quality · PNG`;
}

function promptInputChanged() {
  clearGallery();
  state.imageDataUrl = "";
  state.imageUrl = "";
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
  $("#generateGalleryButton").disabled = true;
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
    $("#generateGalleryButton").disabled = !apiReady;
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
    $("#generateGalleryButton").disabled = true;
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
    $("#regenerateButton").disabled = !apiReady || !state.imageUrl;
    $("#generateGalleryButton").disabled = !apiReady || !state.promptHash;
    if (!apiReady) setGenerationStatus("Add OPENAI_API_KEY to the repository-root .env file.", "error");
  } catch {
    apiReady = false;
    $("#apiDot").className = "error";
    $("#apiStatus").textContent = "Server unavailable";
    $("#generateButton").disabled = true;
    $("#regenerateButton").disabled = true;
    $("#generateGalleryButton").disabled = true;
    setGenerationStatus("The local Flyer Studio server is unavailable.", "error");
  }
}

function regenerateFresh() {
  if (!state.imageUrl || !state.promptHash || !apiReady) return;
  if (!window.confirm(
    "Generate a fresh flyer for this exact prompt? This makes a new paid request and replaces the saved flyer only after the new image succeeds.",
  )) return;
  generateFlyer(true);
}

async function generateFlyer(forceFresh = false) {
  if (!state.compiledPrompt || !apiReady) return;
  clearGallery();
  const button = $("#generateButton");
  button.disabled = true;
  $("#regenerateButton").disabled = true;
  $("#generateGalleryButton").disabled = true;
  button.textContent = forceFresh ? "Regenerating…" : "Generating…";
  setLoading(true);
  setGenerationStatus(
    forceFresh
      ? "Creating a fresh high-quality flyer and bypassing the saved result. This is one paid request."
      : "Creating a high-quality flyer. A new prompt makes one paid request.",
    "",
  );
  try {
    const result = await requestFlyer(payload(), undefined, (retryAfterSeconds) => {
      setGenerationStatus(`Image service is busy. Retrying in ${retryAfterSeconds} seconds…`, "");
    }, forceFresh);
    state.compiledPrompt = result.prompt;
    state.promptHash = result.promptHash;
    state.generatedPromptHash = result.promptHash;
    state.imageDataUrl = result.imageDataUrl;
    state.imageUrl = forceFresh
      ? `${result.imageUrl}${result.imageUrl.includes("?") ? "&" : "?"}fresh=${Date.now()}`
      : result.imageUrl;
    $("#modelSummary").textContent = `${result.model} · ${result.quality} · ${result.size}`;
    $("#compiledPrompt").textContent = result.prompt;
    $("#promptHash").textContent = shortHash(result.promptHash);
    setGenerationStatus(
      forceFresh
        ? "Fresh flyer generated and replaced the saved result for this exact prompt."
        : result.cached
          ? "Loaded the saved flyer for this exact prompt."
          : "Flyer generated and saved for consistent reuse.",
      "success",
    );
    persistState();
  } catch (error) {
    setGenerationStatus(error.message, "error");
  } finally {
    button.textContent = "Generate one";
    button.disabled = !apiReady || !state.promptHash;
    $("#generateGalleryButton").disabled = !apiReady || !state.promptHash;
    setLoading(false);
  }
}

function shuffle(items) {
  const shuffled = [...items];
  for (let index = shuffled.length - 1; index > 0; index -= 1) {
    const swapIndex = Math.floor(Math.random() * (index + 1));
    [shuffled[index], shuffled[swapIndex]] = [shuffled[swapIndex], shuffled[index]];
  }
  return shuffled;
}

function createGalleryCombinations() {
  if (state.sampleCombinations?.length) {
    return state.sampleCombinations.map((sample) => ({ ...sample, status: "loading" }));
  }
  const paletteOrder = shuffle(palettes).slice(0, GALLERY_SAMPLE_COUNT);
  const layoutOrder = shuffle(layouts);
  while (layoutOrder.length < GALLERY_SAMPLE_COUNT) {
    layoutOrder.push(...shuffle(layouts));
  }
  return paletteOrder.map((palette, index) => ({
    palette: palette.id,
    layout: layoutOrder[index].id,
    status: "loading",
  }));
}

function waitForRetry(milliseconds, signal) {
  return new Promise((resolve, reject) => {
    const timer = window.setTimeout(resolve, milliseconds);
    signal?.addEventListener("abort", () => {
      window.clearTimeout(timer);
      reject(new DOMException("Generation cancelled.", "AbortError"));
    }, { once: true });
  });
}

async function requestFlyer(requestPayload, signal, onRateLimit, fresh = false) {
  for (let attempt = 0; attempt <= RATE_LIMIT_RETRIES; attempt += 1) {
    const response = await fetch(`/api/generate-flyer${fresh ? "?fresh=1" : ""}`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestPayload),
      signal,
    });
    const result = await response.json();
    if (response.ok) return result;
    if (response.status === 429 && result.retryable !== false && attempt < RATE_LIMIT_RETRIES) {
      const retryAfterSeconds = Math.min(Math.max(Number(result.retryAfterSeconds) || 60, 1), 120);
      onRateLimit?.(retryAfterSeconds);
      await waitForRetry(retryAfterSeconds * 1000, signal);
      continue;
    }
    throw new Error(
      response.status === 429
        ? `${result.error || "The image service is busy"}${result.retryable === false ? "" : " Try again shortly."}`
        : result.error || "The flyer could not be generated.",
    );
  }
  throw new Error("The flyer could not be generated.");
}

async function generateGallery() {
  if (!state.compiledPrompt || !apiReady || isGeneratingGallery) return;
  clearGallery();
  const sequence = gallerySequence;
  const controller = new AbortController();
  galleryAbortController = controller;
  gallerySamples = createGalleryCombinations();
  isGeneratingGallery = true;
  isViewingGallerySelection = false;
  state.imageDataUrl = "";
  state.generatedPromptHash = "";
  $("#generateButton").disabled = true;
  $("#generateGalleryButton").disabled = true;
  $("#generateGalleryButton").textContent = "Generating 0 / 6";
  setGenerationStatus("Creating six balanced palette and layout samples. Each uncached sample is one paid request.", "");
  renderGallery();
  showImage();

  let nextIndex = 0;
  let completed = 0;
  const worker = async () => {
    while (nextIndex < gallerySamples.length) {
      const index = nextIndex;
      nextIndex += 1;
      const sample = gallerySamples[index];
      try {
        sample.result = await requestFlyer(
          payload({ palette: sample.palette, layout: sample.layout }),
          controller.signal,
          (retryAfterSeconds) => {
            setGenerationStatus(`Image service is busy. Gallery generation will resume in ${retryAfterSeconds} seconds…`, "");
          },
        );
        sample.status = "success";
      } catch (error) {
        if (error.name === "AbortError") return;
        sample.status = "error";
        sample.error = error.message;
      }
      if (sequence !== gallerySequence) return;
      completed += 1;
      $("#generateGalleryButton").textContent = `Generating ${completed} / ${GALLERY_SAMPLE_COUNT}`;
      renderGallery();
      showImage();
    }
  };

  await Promise.all(Array.from({ length: GALLERY_CONCURRENCY }, () => worker()));
  if (sequence !== gallerySequence) return;
  isGeneratingGallery = false;
  galleryAbortController = null;
  const successful = gallerySamples.filter((sample) => sample.status === "success").length;
  const failed = GALLERY_SAMPLE_COUNT - successful;
  $("#generateGalleryButton").textContent = "Generate 6 samples";
  $("#generateButton").disabled = !apiReady || !state.promptHash;
  $("#generateGalleryButton").disabled = !apiReady || !state.promptHash;
  if (successful) {
    setGenerationStatus(
      `${successful} sample${successful === 1 ? "" : "s"} ready${failed ? `; ${failed} failed` : ""}. Select one to make it active.`,
      failed ? "" : "success",
    );
  } else {
    setGenerationStatus("No gallery samples could be generated. Review the errors and try again.", "error");
  }
  renderGallery();
  showImage();
}

function renderGallery() {
  const container = $("#galleryPreview");
  container.replaceChildren();
  gallerySamples.forEach((sample, index) => {
    const palette = paletteById(sample.palette);
    const layout = layouts.find((item) => item.id === sample.layout);
    const button = document.createElement("button");
    button.type = "button";
    button.className = `gallery-card ${sample.status}${sample.selected ? " selected" : ""}`;
    button.disabled = sample.status !== "success";
    button.setAttribute("aria-label", `${palette.name}, ${layout.name}${sample.selected ? ", selected" : ""}`);

    const image = document.createElement("span");
    image.className = "gallery-image";
    if (sample.status === "success") {
      const preview = document.createElement("img");
      preview.src = sample.result.imageUrl;
      preview.alt = `${palette.name} palette with ${layout.name} layout`;
      image.append(preview);
      button.addEventListener("click", () => selectGallerySample(index));
    } else if (sample.status === "error") {
      const error = document.createElement("small");
      error.textContent = sample.error;
      image.append(error);
    } else {
      const spinner = document.createElement("span");
      spinner.className = "gallery-spinner";
      spinner.setAttribute("aria-hidden", "true");
      image.append(spinner);
    }

    const meta = document.createElement("span");
    meta.className = "gallery-card-meta";
    const name = document.createElement("strong");
    name.textContent = palette.name;
    const detail = document.createElement("small");
    detail.textContent = `${layout.name}${sample.result?.cached ? " · Cached" : ""}`;
    meta.append(name, detail);
    button.append(image, meta);
    container.append(button);
  });
}

function selectGallerySample(index) {
  const sample = gallerySamples[index];
  if (!sample?.result) return;
  gallerySamples.forEach((item, itemIndex) => { item.selected = itemIndex === index; });
  state.palette = sample.palette;
  state.layout = sample.layout;
  state.compiledPrompt = sample.result.prompt;
  state.promptHash = sample.result.promptHash;
  state.generatedPromptHash = sample.result.promptHash;
  state.imageDataUrl = sample.result.imageDataUrl;
  state.imageUrl = sample.result.imageUrl;
  $("#compiledPrompt").textContent = sample.result.prompt;
  $("#promptHash").textContent = shortHash(sample.result.promptHash);
  $("#promptVersion").textContent = sample.result.promptVersion;
  $("#modelSummary").textContent = `${sample.result.model} · ${sample.result.quality} · ${sample.result.size}`;
  buildPaletteChoices();
  buildLayoutChoices();
  updateSelectionSummary();
  isViewingGallerySelection = true;
  renderGallery();
  showImage();
  persistState();
  const palette = paletteById(sample.palette);
  const layout = layouts.find((item) => item.id === sample.layout);
  setGenerationStatus(`${palette.name} with ${layout.name} is selected and ready to download.`, "success");
}

function showGallerySamples() {
  isViewingGallerySelection = false;
  showImage();
}

function clearGallery() {
  gallerySequence += 1;
  galleryAbortController?.abort();
  galleryAbortController = null;
  gallerySamples = [];
  isGeneratingGallery = false;
  isViewingGallerySelection = false;
  const button = $("#generateGalleryButton");
  if (button) button.textContent = "Generate 6 samples";
}

function showImage() {
  const image = $("#generatedFlyer");
  const hasCurrentImage = Boolean(state.imageUrl && state.generatedPromptHash === state.promptHash);
  const hasGallery = gallerySamples.length > 0;
  const showGallery = hasGallery && !isViewingGallerySelection;
  $("#galleryPreview").hidden = !showGallery;
  $("#flyerFrame").hidden = showGallery;
  $("#galleryBackButton").hidden = !hasGallery || showGallery;
  image.classList.toggle("visible", hasCurrentImage && !isGenerating);
  $("#emptyPreview").hidden = hasCurrentImage || isGenerating;
  $("#loadingPreview").hidden = !isGenerating;
  image.src = hasCurrentImage ? state.imageUrl : "";
  $("#downloadButton").disabled = !hasCurrentImage || isGenerating;
  $("#regenerateButton").disabled = !apiReady || !hasCurrentImage || isGenerating || isGeneratingGallery;
  $("#previewStatus").textContent = isGeneratingGallery
    ? `Generating gallery · ${gallerySamples.filter((sample) => sample.status !== "loading").length} / ${GALLERY_SAMPLE_COUNT}`
    : isViewingGallerySelection && hasCurrentImage
      ? `Selected · Prompt ${shortHash(state.promptHash)}`
      : showGallery
        ? "Select a sample"
        : isGenerating
          ? "Generating at high quality…"
          : hasCurrentImage
            ? `Prompt ${shortHash(state.promptHash)}`
            : "Waiting for generation";
}

function setLoading(value) {
  isGenerating = value;
  showImage();
}

function filenamePart(value, fallback) {
  const part = String(value || "")
    .normalize("NFKD")
    .replace(/\p{M}/gu, "")
    .toLocaleLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-+|-+$/g, "");
  return part || fallback;
}

function downloadFlyer() {
  if (!state.imageUrl) return;
  const link = document.createElement("a");
  link.href = state.imageUrl;
  const occurrence = state.content.occurrence;
  const eventDate = filenamePart(
    occurrence.startDate || occurrence.recurrence || occurrence.dayLabel,
    "undated",
  );
  const eventName = filenamePart(state.content.event.title, "flyer");
  const palette = filenamePart(state.palette, "palette");
  const layout = filenamePart(state.layout, "layout");
  link.download = `${eventDate}-${eventName}-${palette}-${layout}.png`;
  link.click();
}

function resetFlyer() {
  if (!window.confirm("Start over with the default flyer preset?")) return;
  clearGallery();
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

function clearSavedEdits() {
  if (!window.confirm("Clear browser-saved edits and reload the selected preset? Generated flyers will remain cached.")) return;
  const selectedPresetId = state.presetId;
  clearGallery();
  localStorage.removeItem(STORAGE_KEY);
  state = clone(defaultState);
  if (catalog) {
    state.content.organizers = clone(catalog.organization.organizers);
    state.content.venue = clone(catalog.organization.venue);
    state.catalogVersion = catalog.version;
    const selectedPreset = catalog.presets.find((preset) => preset.id === selectedPresetId);
    applyPreset(selectedPreset?.id || catalog.defaultPresetId);
  } else {
    syncContentControls();
    buildPaletteChoices();
    buildLayoutChoices();
    buildOutputSizeChoices();
    updateSelectionSummary();
    compilePrompt();
  }
  activateTab("content");
  showImage();
  $("#saveStatus").textContent = "Saved edits cleared";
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
