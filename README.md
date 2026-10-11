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

## Make changes to a flyer

Choose a flyer under **Content → Flyer preset**, then edit any populated field.
Changes are included automatically in the prompt and are saved in the current
browser.

### Example: update the Raas Garba flyer

1. Select **Raas Garba & Dandiya Night with DJ**.
2. Change **Event title** from `Raas Garba & Dandiya Night` to
   `Raas Garba Night 2026`.
3. Change **Subtitle** from `with DJ & Special Laser Lights` to
   `with DJ Bhatiya & Special Laser Lights`.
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
  "subtitle": "with DJ Bhatiya & Special Laser Lights"
}
```

## Add a new event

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
"with DJ Bhatiya & Special Laser Lights". Preserve every other field.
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

## Validate changes

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
node --check .\static\app.js
```

Generated images are cached in `.generated_cache/`. Historical references in
`examples/` are for design review and are not required at runtime.
