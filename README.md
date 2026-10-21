# Flyer Studio

Flyer Studio is a local web app for creating event flyers from reusable JSON
presets. Edit the event content and design direction, review the generated prompt,
then create one flyer or a gallery of six options with OpenAI.

> Generating uncached artwork uses the OpenAI API and may incur charges. Your API
> key stays on the local Flask server and is not sent to browser code.

## Getting started

### Requirements

- Git
- Python 3.11 or newer
- An OpenAI API key with image-generation access

### Set up the repository

```powershell
git clone https://github.com/badalyadav/flyer-builder.git
Set-Location .\flyer-builder
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
Copy-Item .\.env.example .\.env
```

Open `.env` and add your key:

```dotenv
OPENAI_API_KEY=your-key-here
PORT=8787
```

Never commit `.env` or share its contents.

### Start the app

```powershell
.\.venv\Scripts\python.exe -m flask --app app run --debug --host 127.0.0.1 --port 8787
```

Open <http://127.0.0.1:8787>. Confirm that **API key ready** appears in the
top-right of the preview.

The development server reloads after source-file changes. Browser edits are saved
locally; use **Clear saved edits** after changing a preset JSON file if older
browser values are still shown.

### If generation fails

- **Failed to fetch / Server unavailable:** confirm the local Flask server is
  running and the browser URL uses its port. Keep the server terminal open while
  using Flyer Studio.
- **API quota unavailable / no credits remaining:** check the API project's
  credit balance, billing and spending limit. `credit_balance_exhausted`,
  `insufficient_quota` and `billing_hard_limit_reached` are not temporary rate
  limits; the app and batch generator do not retry them. Waiting or replacing the
  key with another key from the same project will not restore exhausted credits.
- **Temporary image rate limit:** the browser retries once after the server's
  retry delay, then displays the error if the limit still applies.
- **Artwork validation failure:** rejected model output is retained in
  `.generated_cache/<prompt-hash>.rejected.png` for diagnosis, but is never served
  as a successful flyer. Every final QR code must decode to its intended URL.

## Make changes to a flyer

Choose a flyer under **Content → Flyer preset**, then edit any populated field.
Changes are included automatically in the prompt and are saved in the current
browser.

### Example: update the Raas Garba flyer

1. Select **Raas Garba & Dandiya Night with DJ**.
2. Change **Event title** from `Raas Garba & Dandiya Night` to
   `Raas Garba Night 2026`.
3. Change **Subtitle** from `with DJ & Special Laser Lights` to
   `with DJ Bhatia & Special Laser Lights`.
4. Review the result under **Prompt**, then select **Generate one**.

Before:

![Original Raas Garba title and subtitle](docs/images/raas-garba-before.png)

After:

![Updated Raas Garba title and subtitle](docs/images/raas-garba-after.png)

To make this change the default for everyone, edit
`data/presets/raas-garba-dandiya-night.json` instead of only changing the browser
fields:

```json
"event": {
  "title": "Raas Garba Night 2026",
  "subtitle": "with DJ Bhatia & Special Laser Lights"
}
```

### Revised Raas Garba draft

Select **Raas Garba - Revised Vendor Showcase (Draft)** to start fresh without
changing the original preset. Its config is
[`data/presets/raas-garba-revised.json`](data/presets/raas-garba-revised.json).
It keeps the recorded date, venue, registration links, Haven of Heat sponsor,
temple number and both Pandit Ji numbers. Activities use short captions with
full-color image icons, including **Dandiya sticks - $5**.

**Organic composition is enabled** (`"organicComposition": true`). The image
model designs tickets, registration and contacts together with the artwork.
The server does **not** paint ticket cards or contact bars onto this version.
The revised preset disables the experimental **Preserve original sponsor artwork**
mode (`sponsorship.preserveArtwork: false`): there is no appended plain sponsor
strip or separately generated event canvas. The whole flyer is designed together,
including sponsor recognition and contact typography. Only the exact QR codes
are composited afterward.
QR modules use whole-pixel scaling with a centered white quiet zone so that
non-aligned slot sizes do not distort their module widths.
Prepared sponsor and vendor artwork are supplied as separate image references.
Review their fidelity: organic AI reproduction is not pixel-exact.
**Use complete sponsor image** (`sponsorship.useCompleteArtwork: true`) keeps
the complete main-sponsor references, including their backgrounds and copy.
Haven of Heat retains its black background; Personal Touch retains its dark
teal background and "Your Care, Our Calling" tagline. Coordinated dark insets
blend both into the artwork. This option requires organic composition and named
sponsor artwork; older presets default to using just the brand mark.

This preset defaults to **Large: 2112 x 2640 pixels** (`"outputSize": "large"`).
Both **Generate one** and **Generate 6 samples**, as well as the shared Python
payload builder, use this preset default. You can still select another output
size manually under **Layout**.

**Sponsored By** covers all sponsor and vendor logos together
(`"sponsorship": { "includeVendors": true, ... }`). The first non-empty name in
`sponsors` is the main sponsor by default. With
`sponsorship.equalSponsorProminence: true`, all named sponsors become a centered,
side-by-side pair/group with equal prominence above the supporting brands.
With `sponsorship.surroundMainSponsors: true`, supporting logos instead surround
the compact central pair/group on both sides and below; this requires equal
sponsor prominence. The revised preset now leaves it off: the two main sponsors
sit at the upper center, with all seven supporting brands compactly grouped below.
The revised preset uses Personal Touch on the left and Haven of Heat beside it
on the right, each
approximately 25% more prominent than a supporting logo. Each sponsor can select
an optional `logo` filename; the first sponsor can use `sponsorship.artwork`.
Every co-main sponsor requires artwork. This shared-heading option
requires named sponsorship and organic composition; turn it off to restore
separate sponsor/vendor recognition.
`sponsorship.mainSponsorLabel` optionally prints a label with the first named
sponsor only; the revised preset leaves it empty, with no sponsor-tier caption.
The editor exposes this field under Sponsors. A label requires organic
composition and a named main sponsor; it never gives the other brands that tier.

Both registration sections enable `"enclosed": true`. The model draws their
own coordinated ornamental boxes, not the server. Edit the event description,
attendee registration details and vendor invitation to change the warm welcome
and explanatory copy. The visual subject asks for moderate density: rich
dancers, selected marigold/diya accents and a subtle DJ backdrop, balanced with
generous whitespace, legible text and fewer competing decorations. The Diwali
invitation retains small market illustrations rather than a dense collage. Enclosure
and shared-heading controls are also available in the editor.

The revised preset sets `qrCodeScale: 1.2`: both registration QR slots have
20% larger **side lengths** (44% more area), including their white quiet zones.
The template, slot detection and batch/editor payloads use this setting.
`organizerLogoScale: 0.8` reduces the temple mark, not Sanatan LLC.
Both scales are editable under Artwork; older presets default to `1`.
The legacy fixed information-panel layout rejects enlarged QR codes rather than
overwriting its ticket columns; use organic composition for larger codes there.

The nine current brands are **Haven of Heat**, **Personal Touch**, **Tandoori Bites**, **Seattle
Samosa**, **Satguru Jewellers**, **RestoPros**, **Jewelry | Chaniya Choli** and
**RayArc Financial** and **Sanatan LLC**. Current artwork lives in `static/assets/sponsors/` and the
revised preset identifies the exact active files. Satguru now uses the supplied
burgundy script/gold lotus mark, not the earlier uppercase wordmark.
**Haven of Heat uses the approved matching-height black card**
(`prepared-haven-of-heat.png`), including its primary tagline and enlarged
website, phone and email. `haven-of-heat-approved-card.png` is the input to the
logo-preparation script, so rerunning it preserves the reviewed card.
The revised preset selects the `prepared-*` assets: Satguru's extracted script,
gold lettering/lotus/flourishes; the transparent supporting marks; and Chaniya
Choli with **its original tilt and opaque white interior**. Its descriptive
printed wording identifies it until its full business name is confirmed.
RestoPros' blue lettering and outline are darkened 35% for contrast, without
changing its orange flame, geometry or transparency; the supplied original is preserved.
Haven of Heat and Personal Touch share the main-sponsor presence without printed
tier labels; the seven supporting brands remain `standard`. Sanatan LLC's supplied
gold ashtadal logo appears last in the supporting row, separate from the temple's
organizer logo. The design can spread these logos
over two balanced rows, without empty placeholder boxes or invented tier captions.
The current local handoff is `generated-flyers/raas-garba-regenerated/`, mirrored to
the OneDrive `flyers/raas-garba-regenerated/` folder. Each contains six PNGs in
`flyers/`, a review preview, a config snapshot, a project ZIP and `logos/` with
all nine sponsor images plus the temple logo. `logos/supplied-originals/`
preserves the supplied source images separately. Superseded Garba export folders
and loose OneDrive Garba review batches have been retired. Source presets,
prepared/original logo assets and unrelated event exports are retained.
The sponsor composition is model-directed: Personal Touch and Haven of Heat form
the upper-center pair, with the seven supporting logos filling the space beneath
and around their lower edges. The compositor fits real silhouettes proportionally between the generated sponsor
heading and contact footnote, rather than letting fixed coordinates cover native
lettering. Main sponsors retain equal prominence and their original reading order.
Their complete original artwork and dark backgrounds remain the reference.
The prompt asks for a small localized charcoal/teal wash behind the pair,
not full-width fabric, isolated drop-shadow tiles or ornate frames.
It explicitly rejects a separate pale sponsor rectangle and straight horizontal seam.
The model should blend registration, sponsors and contacts through continuous
paper texture, lighting and restrained textile transitions, with localized light
ground behind supporting lettering and a subtle shared tonal wash around the dark
main cards. Use the full flyer as context rather than painting an isolated footer.
No background tiles, geometric remapping or software-painted background strips
are used. Exact logo artwork and machine-generated QR codes retain their fidelity.

For a clean revised generation, use the revised preset's six `generationSamples`
with `generate_flyer(..., force=True)`. Its subtitle is
`with DJ Bhatia & Special Laser Lights`. The organic prompt requires native,
consistent typography and rejects correction patches or highlighted replacement
words. Generate from the canonical prompt and brand references, not from a
previous flyer or a localized text-edit mask. In this organic path, the model
renders the entire event composition, including every line of text, from scratch.
The revised preset enables `sponsorship.preserveBrandAssets`: prepared logos and
functional QR codes are inserted at native recognition/registration openings after
generation. The model must not redraw brand lettering; only original prepared
logo artwork is fitted into the measured native heading/footnote boundaries.
Freestanding dark wordmarks require light ground; self-contained badges retain
their original opaque interiors.
The QR guide reserves generous scan space. Final code squares must meet the
configured minimum (330 pixels for this revised large preset). Near-white native
openings are normalized to equal size; expansion is limited to 10% and an edge
guard rejects nearby text or ornament before placing any code.
Each exact code fills the detected square, with only its required quiet border.
Prepared-brand QR rendering scales the whole module matrix to the full allocated
square with nearest-neighbor edges, avoiding the surplus white padding caused by
centering a smaller integer-multiple image. Legacy QR rendering remains unchanged.
All surrounding texture, sponsor blending, typography and
lighting are painted by the model together; no event text or background is patched
afterward. Disable that option only when model-rendered, reference-guided logos
are acceptable instead of exact prepared artwork.
Prepared-brand mode supplies a fresh schematic guide made from the current event
config to keep the hero, concise activity row, registration, sponsor footprints
and compact two-row contacts from colliding. The guide uses readable dark ink on
light paper, not low-contrast text on the palette's dark background.
The guide is not a prior flyer and its text is not
restored into the generated result. Sponsor images and names are withheld from
the image model to prevent redrawn duplicates; the original assets are used only
by the exact final logo compositor.
For organic compositions with brand references, the QR guide places registration
squares above the sponsor area rather than competing with the logos at the
bottom. The canonical prompt includes those exact square coordinates.

The latest two-logo review is in
`design-assets/raas-garba-logos/review-two-main-sponsors/`, mirrored into the
OneDrive logo folder. Both review cards are **1024 x 682 pixels**. Haven of Heat
uses its original house/heat symbol, wordmark, primary slogan, website, phone and
email on a dark vertical card, excluding the advertisement QR and right-hand
panel. The secondary "science of heat and cold" slogan is omitted so the original
contact artwork can be enlarged across two rows, with a little more top margin.
Text is extracted, not retyped; the symbol is enlarged uniformly and
low-level background compression specks are cleaned. Personal Touch retains the
complete latest supplied image byte-for-byte. Both originals,
a side-by-side preview and a checksum manifest are included. These review files
are also the installed main-sponsor cards used in the flyer layouts.

**Before publishing:** confirm the full business name behind the circular
jewelry/chaniya choli logo and any additional notes.
The revised preset uses the confirmed fees: $14 general admission (age 10+), $12.75 per person for
groups of 5-10 (age 10+), free for children under 10 and seniors age 65+.
Edit these under **Attendee registration & tickets**.
Haven of Heat's Platinum recognition is a sponsor label, not a vendor-stall tier.

### Preparing sponsor logos separately

```powershell
.\.venv\Scripts\python.exe .\scripts\prepare_garba_logos.py
```

Add `--install` to copy the prepared images into `static/assets/sponsors/`
under `prepared-*` filenames for selection by the revised preset.

This creates `design-assets/raas-garba-logos/` with individual `prepared/`
PNGs, byte-identical `originals/`, comparison `previews/`, `logo-review.jpg`
and a checksum/dimensions/transparency manifest. Plain black or white mattes
are removed where appropriate, with soft-edge decontamination:

- **Haven of Heat:** keep the complete previously supplied black-background
  image byte-for-byte, including all copy. No new replacement attachment was
  available for this revision.
- **Personal Touch:** keep the entire supplied dark teal image byte-for-byte.
- **Sanatan LLC:** keep the supplied gold/ivory artwork and its existing
  transparent exterior byte-for-byte; do not remove its ivory center.
- **Chaniya Choli:** remove only the exterior background. Keep its original
  white interior, circular border, lettering and tilt; do not straighten it.
- **Satguru Jewellers:** extract the original script, gold lettering, lotus,
  heart and flourishes onto transparency, excluding the photo/background and
  large advertisement frame. This source-specific extraction is calibrated
  to the approved 381 x 214 source and rejects unexpected dimensions.
- **Tandoori Bites, Seattle Samosa, RestoPros and RayArc Financial:** remove
  their plain mattes as before.

All prepared images retain their source dimensions. Originals are never edited.

This preparation step does **not** generate flyers or overwrite original
sponsor assets. Without `--install` it only creates the review pack.

Under **Vendor showcase**, add confirmed businesses and select **Platinum
Vendor** or **Vendor**. Put approved images in `static/assets/sponsors/` and enter
their filenames (lowercase letters, digits and hyphens; PNG, JPG, JPEG or WebP).
Each vendor needs a name and logo; a product/business photo is optional.
The equivalent config entry is:

```json
"vendors": [
  {
    "name": "Approved business name",
    "tier": "platinum",
    "logo": "business-logo.png",
    "image": "business-photo.jpg"
  }
]
```

Use `"tier": "standard"` for other vendors and `""` for an omitted photo.
These are schema examples, not confirmed businesses or included assets.
Up to 12 vendors are supported. Confirmed Platinum Vendors receive extra
prominence; empty tiers are not printed. Changing an image invalidates the
cached prompt. Vendor recognition is separate from the vendor-registration QR.
With **Organic composition** off, the original protected-panel rendering remains
available for older presets. Reselect the revised preset after reloading to
replace earlier saved browser edits with the new composition and vendor list.

## Add a new event

### Temple information notices

Select **Temple Notices → Temple Food Guidelines - A Gentle Reminder** for an
evergreen food-guidelines flyer with original cream, maroon, and gold styling.
It uses the shared temple logo, address, and contacts, with no date, program,
registration, donation appeal, or QR code. Edit the introduction under
**Event or notice**, the ingredient list and label-checking reminder under
**Activities**, and the closing thank-you under **Footer**.

The reusable preset is `data/presets/temple-food-guidelines.json`.
Use `"flyerType": "information"` for other evergreen temple notices; keep
the occurrence fields blank and the schedule empty when they do not apply.

### Event presets

Each file in `data/presets/` becomes an option in the flyer preset dropdown.
The quickest approach is to copy the closest existing preset, rename the file,
and give it a unique `id`.

For example, create `data/presets/community-diwali-dinner.json`:

```json
{
  "id": "community-diwali-dinner",
  "name": "Community Diwali Dinner",
  "description": "A festive community dinner and diya-lighting event.",
  "flyerType": "event",
  "event": {
    "title": "Community Diwali Dinner",
    "subtitle": "Dinner, diyas & community",
    "category": "Community event",
    "description": "Join us for a festive vegetarian dinner and diya lighting."
  },
  "occurrence": {
    "dayLabel": "Saturday",
    "startDate": "2026-11-07",
    "endDate": "",
    "startTime": "18:00",
    "endTime": "21:00",
    "recurrence": ""
  },
  "schedule": [],
  "visualSubject": "A warm community Diwali dinner with diyas, rangoli, marigolds, and welcoming family tables.",
  "palette": "kumkum-marigold",
  "layout": "balanced"
}
```

Reload the app and select the new preset. Add optional sections such as
registration, fees, vendors, activities, contacts, and calls to action by copying
their structure from a similar preset.

![A new JSON preset available in Flyer Studio](docs/images/new-event-preset.png)

Shared organizer, venue, contact, and sponsorship defaults are in
`data/flyer-catalog.json`. Change that file only when the new value should apply
across presets that use the shared defaults.

## Make changes with GitHub Copilot

Open the repository in VS Code and ask Copilot Chat to edit the relevant JSON
files. State the exact file, fields, and values, and ask it to preserve all other
content.

Example prompts:

```text
In data/presets/raas-garba-dandiya-night.json, change the event title to
"Raas Garba Night 2026" and the subtitle to
"with DJ Bhatia & Special Laser Lights". Preserve every other field.
```

```text
Create data/presets/community-diwali-dinner.json by following the schema of the
Raas Garba preset. Use November 7, 2026 from 6:00 PM to 9:00 PM, title it
"Community Diwali Dinner", use the kumkum-marigold palette and balanced layout,
and describe a warm dinner scene with diyas, rangoli, and marigolds.
```

```text
Update the Community Diwali Dinner preset to add two schedule entries:
Diya Lighting at 6:00 PM and Dinner at 7:00 PM. Do not change other fields.
Then validate that every JSON file in data/presets is valid JSON.
```

Review Copilot's diff before accepting it. Reload Flyer Studio and use
**Clear saved edits** if the browser still shows an older local copy.

## Change the design

### Color palette

Open **Palette** and choose one of the eight curated palettes, or select
**Choose for me**. A preset's default is stored in its `palette` field, for
example:

```json
"palette": "kumkum-marigold"
```

![Choosing a color palette in Flyer Studio](docs/images/change-color-palette.png)

### Layout

Open **Layout** and choose **Balanced**, **Hero top**, **Hero left**,
**Centered**, or **Schedule first**. Store the default in JSON with one of:
`balanced`, `hero-top`, `hero-left`, `centered`, or `schedule-first`.

### Resolution

Under **Layout**, choose:

- **Standard — 1088 × 1360** for normal 4:5 mobile sharing.
- **High resolution — 2112 × 2640** for a larger print-ready 4:5 image.

Both sizes are generated directly; the app does not crop the result.

![Choosing a layout and output resolution](docs/images/change-layout-resolution.png)

### Artwork direction

Open **Assets** and edit **Artwork direction**. Describe the subject, mood,
people, setting, decorations, lighting, important symbols, and areas that should
remain clear for text. The preset default is the `visualSubject` value.

Example:

```text
Show a joyful multigenerational Garba circle in colorful regional attire,
decorated dandiya sticks, marigold garlands, brass lamps, and warm festival
lighting. Keep calm, high-contrast space at the top for the title and preserve
clear lower panels for registration details. Do not add decorative words.
```

Use **Include official organizer logo** only when the organizer logo should be
part of the generated design.

![Editing the artwork direction and logo setting](docs/images/change-artwork-direction.png)

### Generate six options

Select **Generate 6 samples** to create six palette-and-layout variations. This
makes multiple paid image requests. Select a sample to make it active, then use
**Download flyer**. Use **Regenerate fresh** only when you want to bypass the
cached image for the exact current prompt.

![Generate one flyer or six sample options](docs/images/generate-six-options.png)

### Historical single-sponsor Garba tools

The following older commands target the original single-sponsor preset, not the
current revised nine-brand flyer. Their historical export folders have been
removed. Pixel-preserving commands require the original exports restored from Git
history; they are not the workflow for the fresh revised set described above.
The old source preset and tools remain available for compatibility.

#### Earlier fresh balanced-copy flyers

```powershell
.\.venv\Scripts\python.exe .\scripts\generate_garba_sponsor_batch.py --fresh-from-preset
```

This makes six fresh paid image requests, never edits a previous flyer, and
bypasses the image cache. A design can retry up to twice if artwork validation
fails. Results, a preview, ZIP, and generation manifest are in
`generated-flyers/raas-garba-dandiya-night/fresh-balanced/`.

`data/presets/raas-garba-dandiya-night.json` contains the balanced visible copy and
six `generationSamples`. They use **Balanced**, **Centered**, and **Hero top**
twice each, with Temple Maroon, Saffron Sunrise, Lotus Rose, Sandalwood, Temple
Orange, and Auspicious Yellow. The browser's **Generate 6 samples** button uses
these same JSON combinations instead of randomly selecting a side-by-side layout.
Other presets keep their existing randomized behavior.

The JSON includes a short welcoming introduction, helpful activity descriptions,
and a fuller vendor invitation, without a redundant schedule strip or repeated
closing invitation. It retains
the full venue/address, DJ and laser lights, ticket age/group eligibility, every
prize category, the $5 dandiya price, vendor registration, and both QR codes.
`contactsInFootnote: true` places all temple and priest details at the bottom,
separate from the sponsor.

`sponsorship.artwork` names `haven-of-heat-card.png` in `static/assets/sponsors/`.
Its original mark and lettering are copied from the supplied banner, not retyped.
The server protects and reapplies the sponsor, ticket, vendor, and contact panels
from JSON on the newly generated artwork to prevent clipped prices or contacts.
The lower panels use distinct coordinated surfaces: warm ivory for tickets,
amber for vendors, and a dark footnote, rather than one broad monochrome band.
Vendor instructions sit beside the QR code instead of leaving that area empty.
Brand-asset changes invalidate the prompt cache.

In the browser, reselect the Garba preset to load its latest JSON; use
**Clear saved edits** first if older browser content persists. **Contacts in
footnote** and **Exact sponsor artwork** are editable in the content section.

The earlier rich-artwork command without `--fresh-from-preset` still reuses the
first sponsor batch in `generated-flyers/raas-garba-dandiya-night/haven-of-heat/`.

#### Earlier simplified warm versions

```powershell
.\.venv\Scripts\python.exe .\scripts\update_garba_originals.py --simplified
```

Creates six warm-color versions of the first approved **stacked** layout, not
side-by-side artwork layouts. It reuses the original dance illustration, removes
repeated descriptions and schedule text, and keeps the essential event details,
five short highlight labels, current prices, and two registration QR codes.

Haven of Heat gets a dedicated full-width sponsor panel with its exact supplied
mark and lettering. The official organizer logo stays small and is placed from
the original asset. Temple and Pandit Ji contact numbers appear only in the
separate **EVENT CONTACTS** footer, never inside the sponsor panel.

The command verifies both QR codes and saves six 1088 × 1360 PNGs, a preview, and
a ZIP to `generated-flyers/raas-garba-dandiya-night/warm-simplified/`.
It makes no image API requests and leaves all earlier versions untouched.

#### Earlier pixel-preserving updates

```powershell
.\.venv\Scripts\python.exe .\scripts\update_garba_originals.py
```

This updates the six approved `2026-10-24-dandiya-dj-bhatiya-*.png` originals
without regenerating their artwork or changing the canvas size. Only the ticket
price rectangle and the existing center contact panel change. The center panel
shares space between sponsor recognition and all existing event contacts.
Everything outside those two rectangles, including the original registration QR
codes, is preserved pixel-for-pixel. Both codes are decoded before export.

The sponsor's house mark **and lettering** are cropped together from the supplied
banner and scaled proportionally; neither is redrawn, retyped, or recolored.
This command makes no image API requests and leaves the original files untouched.
It saves the six PNGs, a preview sheet, and a ZIP to
`generated-flyers/raas-garba-dandiya-night/original-layouts-with-sponsor/`.

The historical preset's **Generate 6 samples** button generates new compositions
rather than locking approved layouts. For current revised flyers, use the revised
preset with **Preserve prepared brand assets**, not these old update commands.

#### Earlier fresh-design batch

The earlier batch generator creates new artwork with a protected lower-center
sponsor card rather than preserving the original layouts:

```powershell
.\.venv\Scripts\python.exe .\scripts\generate_garba_sponsor_batch.py
```

The original preset used by this earlier script retains $15 for general entry (age 10+), $12.75 per person
for groups of 5–10 (age 10+), and free for children under 10 and seniors age 65+.
Early-bird tiers are no longer advertised.
Use the revised preset in the browser for the updated $14 general entry price.

This makes six paid image requests, with up to one additional attempt per design
if QR validation fails. Optional `--layout-reference` accepts a reference image.
The original banner is stored in `static/assets/sponsors/haven-of-heat-banner.png`.
The script typesets the lower contact, ticket, sponsor, and vendor panels after
generation to preserve exact wording, branding, prices, and scannable codes.
The browser's standard generator includes the sponsor name
but does not apply this batch-specific card.

Results, a numbered preview sheet, and a ZIP containing all six PNGs are saved to
`generated-flyers/raas-garba-dandiya-night/haven-of-heat/`. Existing flyers are
not modified. Rerunning the script reuses exported artwork, refreshes its lower
panels, and generates only missing designs.

## Validate changes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check .\static\app.js
```

Generated images are cached in `.generated_cache/`. Historical references in
`examples/` are for design review and are not required at runtime.
