# Flyer Studio

A local, prompt-first flyer generator for temple events. A small set of event inputs
is compiled into a canonical prompt matching the original notebook experiment.

Historical flyer references are retained in `examples/`. They are examples for
design review only and are not required at runtime.

## Run locally

Clone the repository and create an isolated Python environment:

```powershell
git clone git@github.com:badalyadav/flyer-builder.git
Set-Location .\flyer-builder
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r .\requirements.txt
Copy-Item .\.env.example .\.env
```

Add your own OpenAI API key to `.env`, then, with the virtual environment
already active, start the application in development mode:

```powershell
python -m flask --app app run --debug --host 127.0.0.1 --port 8787
```

Open <http://127.0.0.1:8787>. The development server automatically reloads
when source files change.

The server reads `OPENAI_API_KEY` from the repository-root `.env` file. The key is
never sent to browser code. Each uncached flyer makes a paid OpenAI image request
with quality fixed to `high`.

## Current workflow

1. Choose a ready-made flyer preset from one dropdown. Included examples are
   **Ganesh Utsav**, **Ganpati Visarjan**,
   **Raas Garba & Dandiya Night with DJ**,
   **Diwali Mahotsav**, **Maha Shivaratri**, **Holi Celebration**,
   **Radha Ashtami Mahotsava**, **Weekly Sundarkand Paath**,
   **Sat-Narayan Katha**, **Sundarkand Path**, and a minimal
   **Sarva Pitru Amavasya** Tarpan invitation, plus the multi-day
   **Nav-ratri Pujan** program. Nine individual
   **Shardiya Navratri day** profiles provide the date, Navdurga form, significance,
   deity-specific artwork direction, daily program, special Kanjak Puja when
   applicable, and an editable sponsor list.
   Each preset supplies the event copy, date or recurrence, schedule, artwork
   direction, palette, layout, and footer. Dated presets are listed
   chronologically with an ISO date or date range before the preset name.
2. Edit the organizer, event, date and time, venue, and program schedule. Attendee
   registration has its own details, fee structure, destination, and exact QR code.
   For a recurring program, enable **Generate for a specific occurrence** to add
   that instance's calendar date while retaining the recurring cadence on the flyer.
   Vendor registration is a separate call-to-action with its own destination and
   exact QR code, while activities and attractions have dedicated repeatable rows.
   Other grouped details remain available for information that does not belong to
   registration, vendors, or activities. Expand
   **Optional rich details** for highlights,
   sponsors, contacts, calls to action, and footer copy.
   For multi-day programs, schedule rows without a date repeat every day. Set a
   date for a special ceremony, and optionally identify its devotion or deity.
   Multi-day presets can also include day-by-day rows for a divine form,
   spiritual significance, and important observance without affecting other
   flyer types.
3. Keep the defaults or choose from eight warm, temple-appropriate general palettes:
   maroon, saffron, orange, yellow, red, lotus rose, kumkum-marigold, and
   sandalwood. Then adjust the **Layout**, 4:5 canvas size, and **Assets** tabs.
   Each palette assigns dominant, supporting, text, and accent colors rather than
   supplying an unordered color list. Preset-only ceremonial colors remain
   available when required—for example, the fixed 2026 Navratri day colors—but
   are excluded from normal palette selection and randomized galleries. Generate
   directly at 1088×1360 or 2112×2640. These are exact 4:5
   dimensions accepted by the image API; generated artwork is never cropped.
4. Inspect the canonical prompt and its stable fingerprint in the **Prompt** tab.
5. Use **Generate one** for the current palette and layout, or **Generate 6 samples**
   for a rotating gallery drawn from the eight palettes and five layouts with
   balanced randomized combinations. Gallery generation runs two requests at a
   time.
6. Select a gallery sample to make it the active flyer, then download its PNG or
   start again. Downloads use the event date, event, palette, and layout in the
   filename, such as
   `2026-09-14-ganesh-chaturthi-maroon-gold-balanced.png`, including when using
   the browser's **Save image as** action. Flyers without a date use `undated`.
7. If the saved result for the exact current prompt is not satisfactory, use
   **Regenerate fresh**. It bypasses the matching cache entry, makes one new paid
   image request, and atomically replaces the cached PNG only after generation and
   QR verification succeed. A failed fresh generation leaves the prior flyer intact.

Each preset is a standalone JSON file in `data/presets/`. Add another JSON file
there to make a new option appear in the dropdown. Shared organization, venue,
contact, and sponsorship defaults live in `data/flyer-catalog.json`. The shared
contact block includes the temple website and `rhtccinfo@gmail.com`. Generated
flyers render only supplied copy: decorative filler slogans and side text are
prohibited, while up to two short devotional phrases may be used when explicitly
provided by the preset.

The sections are predefined to keep setup practical. The organizer starts with the
Redmond Hindu Temple & Culture Center name and website logo. Additional rows are
available for schedule items, highlights, sponsors, contacts, and actions.

Registration QR codes are generated from the HTTPS destinations entered in the
attendee and vendor sections. Before artwork generation, the server embeds each
pure-white QR slot into a full-canvas template and marks those rectangles as
protected in the image-edit mask. The model sees blank slots—not QR patterns—and
composes matching attendee, vendor, or sponsorship calls-to-action around them.
The template supports one through four QR categories and does not depend on
generated transparency metadata or model-drawn QR pixels.

After generation, the server re-pastes every exact QR at its protected template
slot's detected output coordinates. It finds bright, solid, near-square connected
regions of the expected QR scale in the lower half of the returned artwork, rejects
output without enough valid slots, and assigns valid slots left-to-right to the
configured categories. Multiple detected slots are normalized around their detected
centers to the same largest square size, so every QR box is identical. It then
decodes every final crop and requires an exact match to its configured HTTPS
destination. An invalid or unverifiable flyer is never cached or returned.
Destinations are included in the prompt fingerprint, so changing either URL cannot
reuse a flyer cached for an older code.

Sponsorship is optional and supports two workflows: a call for sponsors using the
configured donation destination and phone number, or a list of confirmed sponsors
displayed as repeatable sponsor-name lines under an editable heading such as
“Sponsored by.”
New presets use **Call for sponsors** by default unless they explicitly select a
different sponsorship mode. When the sponsorship call is shown, its phone number
is omitted from contact details to avoid repeating it on the flyer.
QR references use nearest-neighbor module scaling to fill each detected slot
without adding canvas padding, while retaining the standard four-module quiet zone.
The server
asks OpenAI to preserve each protected blank slot and compose around it without drawing
duplicates or QR-like RGB content. Protected blank-slot placement, deterministic
server-side QR compositing, and decode checks make the cached and returned PNG
authoritative.

The official organizer logo is enabled by default and can be disabled from the
**Assets** tab. It is always requested at high fidelity as a compact supporting
mark roughly 8–10% of the canvas width. Because the image model composes the flyer,
this is an approximate canvas-width constraint rather than a post-generation pixel
resize. Logo-free flyers use text-only generation unless a protected QR template
is required.

The server sends the temple logo to the image-edit endpoint as an image reference.
The image model is instructed to reproduce it once at roughly 8–10% of the canvas
width while preserving its proportions, colors, lettering, scripts, Om symbol,
borders, and fine details without redrawing or restyling it. No post-generation
logo overlay is applied.

The first generation for a prompt makes a paid OpenAI request. The server caches the
result by prompt fingerprint, so repeating identical inputs returns the identical
saved flyer without another image-generation request. Draft text autosaves in the
current browser; use **Clear saved edits** to discard those browser modifications
and reload the selected preset. Generated images remain server-side in
`.generated_cache/` and are not removed by that button. Use **Regenerate fresh** to
bypass and safely replace only the generated flyer matching the current prompt.

Generate one flyer for each of the nine dated Navratri day presets sequentially:

```powershell
.\.venv\Scripts\python.exe .\scripts\generate_navratri_batch.py
```

The batch uses each preset's fixed day palette and named sponsors, reuses matching
cached images, waits and retries temporary image rate limits, and exports completed
PNGs to `generated-flyers/navratri-2026/`. Rerun the same command to resume without
regenerating exported days.

Create one family-specific Mata Ka Jagran flyer for each named sponsor group from
the approved master artwork:

```powershell
.\.venv\Scripts\python.exe .\scripts\generate_jagran_family_variants.py
```

This offline command keeps the approved flyer artwork unchanged and replaces only
the sponsor panel. It updates the shared-sponsor flyer and exports one PNG per
sponsor group to
`generated-flyers/mata-ka-jagran/family-variants/` without calling an image API.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check .\static\app.js
```
