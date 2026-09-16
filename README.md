# Flyer Studio

A local, prompt-first flyer generator for temple events. A small set of event inputs
is compiled into a canonical prompt matching the original notebook experiment.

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
never sent to browser code. Clicking **Generate artwork** makes a paid OpenAI image
request with quality fixed to `high`.

## Current workflow

1. Choose one of the two initial flyer templates:
   - **Events & Festivals** selects the nearest upcoming event from the 2026–2028
     calendar CSV files by default. An optional program preset can add schedule
     details without replacing the selected event.
   - **Recurring Events** requires a reusable preset such as Sundarkand Paath,
     Satyanarayan Katha, or Rudra Abhishekam. The preset supplies event copy,
     recurrence, schedule, artwork direction, and footer.
2. Edit the organizer, event, date and time, venue, and program schedule. Expand
   **Optional rich details** for highlights,
   sponsors, contacts, calls to action, and footer copy.
3. Keep the defaults or adjust the **Palette**, **Layout**, 4:5 canvas size, and
   **Assets** tabs. Generate directly at 1088×1360 or 2112×2640. These are exact
   4:5 dimensions accepted by the image API; generated artwork is never cropped.
4. Inspect the canonical prompt and its stable fingerprint in the **Prompt** tab.
5. Use the shared **Generate flyer** button from any tab.
6. Download the generated PNG or start again.

Calendar CSV files remain the source of dated festival facts. Shared organization
details, flyer-type behavior, and reusable program schedules live in
`data/flyer-catalog.json`, so program information does not need to be duplicated
across yearly calendars.

The sections are predefined to keep setup practical. The organizer starts with the
Redmond Hindu Temple & Culture Center name and website logo. Additional rows are
available for schedule items, highlights, sponsors, contacts, and actions.

Sponsorship is optional and supports two workflows: a call for sponsors using the
default donation QR and phone number, or a list of confirmed sponsors displayed as
repeatable sponsor-name lines under an editable heading such as “Sponsored by.”
The QR reference is generated directly from its verified Clover destination at
492×492 with integer-width modules and a four-module quiet zone. For calls for
sponsors, the server places the exact QR into a full-size input template and protects
only that QR island with a same-size edit mask. OpenAI composes the sponsorship copy
and ornamentation around the fixed QR as an integrated part of the flyer. No
placeholder detection, post-generation overlay, cropping, or resizing is used.

The official organizer logo is enabled by default and can be disabled from the
**Assets** tab. Logo-free flyers use text-only generation unless a protected QR
template is required.

The server sends the temple logo to the image-edit endpoint as an image reference.
The precision-focused image model is instructed to integrate that logo into the
generated composition while preserving its identity. No post-generation logo
overlay is applied.

The first generation for a prompt makes a paid OpenAI request. The server caches the
result by prompt fingerprint, so repeating identical inputs returns the identical
saved flyer without another image-generation request. Draft text autosaves in the
current browser; generated images remain server-side in `.generated_cache/`.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check .\static\app.js
```
