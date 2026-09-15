# RHTCC Flyer Studio

Local-only application for composing RHTCC event flyers and generating
text-free background artwork through OpenAI.

## How it works

- `server.js` listens only on `127.0.0.1`; it is not exposed to the network.
- The server reads `OPENAI_API_KEY` from the ignored `.env` file.
- Browser code calls the local `/api/generate-artwork` endpoint and never sees
  the API key.
- OpenAI generates the creative background.
- The local SVG renderer adds exact event text, dates, schedules, branding,
  sponsors and QR codes.
- Layout propositions define both deterministic content regions and the
  composition constraints sent to OpenAI.
- Historical flyers can be selected as inspiration references without being
  embedded in the exported flyer.

There is no cloud authentication or online deployment configuration.

## Project contents

```text
flyer_studio/
  api/                         Local artwork service and tests
  assets/                      App-owned logo and deity artwork
  data/                        App-owned calendar event snapshot
  .env.example                 API-key configuration template
  .gitignore                   Excludes local secrets and generated files
  app.js                       Editor, SVG renderer and PNG export
  studio-config.js             Palettes, layouts, assets and inspiration catalog
  index.html                   Application page
  package.json                 Start and test commands
  server.js                    Loopback-only local web/API server
  studio.css                   Application styles
```

The project does not require files from the RHTCC website at runtime.

## Setup

Requires Node.js 20 or newer.

From the `flyer_studio` directory:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and replace the placeholder:

```text
OPENAI_API_KEY=your-openai-project-key
```

Do not commit `.env`, paste the key into browser fields, or add it to
`app.js`.

## Run

```powershell
npm start
```

Open:

```text
http://127.0.0.1:8787/
```

The header reports either **Local API ready** or **API key needed**. Restart
the server after changing `.env`.

The server deliberately binds to `127.0.0.1`; other computers cannot connect
to it. It does not enable CORS and serves only the files required by the app.

## Test

```powershell
npm test
```

Tests use a mocked OpenAI response and do not consume API credits.

## Updating the calendar snapshot

The project owns `data/calendar-events.generated.js`. If a newer calendar file
is available, replace this snapshot before starting the application.

## Safety and cost controls

- Only `gpt-image-2.5-flare` and `gpt-image-2.5-sunburst` are accepted.
- Model, style, aspect ratio and text lengths are validated server-side.
- Prompts require text-free artwork and leave room for deterministic details.
- Selected palettes, layout regions, content density and inspiration direction
  are compiled into the artwork prompt.
- The local process permits five generations every 15 minutes.
- Provider errors do not include the API key.
- Generated religious imagery requires human review before publication.

Configure an OpenAI project budget and usage alerts even though the server is
local-only.
