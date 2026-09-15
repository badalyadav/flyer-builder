# Project Structure

## Project type

Local full-stack web application: a static browser editor plus a loopback-only Node.js HTTP/API service.

## Top-level structure

| Path | Role |
|---|---|
| `index.html` | Single editor page and all user input controls |
| `app.js` | Browser state, event loading, SVG templates, preview, generation calls, and PNG export |
| `studio-config.js` | Shared palette, layout proposition, embedded artwork, and inspiration catalogs |
| `studio.css` | Editor and preview presentation |
| `server.js` | Local static server, health endpoint, artwork endpoint, and `.env` loading |
| `api/generate-artwork/service.js` | Request validation, prompt construction, rate limiting, and OpenAI image call |
| `api/generate-artwork/service.test.js` | Node test coverage for the artwork service |
| `data/calendar-events.generated.js` | Generated browser-readable snapshot containing 52 calendar events |
| `assets/deities/` | Six selectable images that can be embedded in a flyer |
| `assets/logo.svg` | Temple logo embedded by the renderer |
| `examples/` | Eighteen historical flyer images; six curated references are served as inspiration-only choices |
| `.env` / `.env.example` | Local secret configuration and safe template |
| `package.json` | Node runtime requirement and start/test scripts |

The generated event file says it originates from `content/calendar-events.csv` through `tools/sync-calendar-events.ps1`, but those source paths are not present in this repository snapshot.

## Runtime entry points

1. `npm start` executes `server.js`.
2. The server binds to `127.0.0.1:8787`.
3. `GET /` returns `index.html`.
4. The page loads `data/calendar-events.generated.js`, the external QR library, and `app.js`.
5. The browser calls `GET /api/health` and optionally `POST /api/generate-artwork`.

## Existing layers

### Source data layer

- The event snapshot provides title, date, category, type label, source metadata, description, venue, tithi, and icon.
- The current snapshot does not contain program schedules, sponsors, CTA labels, or registration/detail URLs.

### Editor state layer

- One in-memory `state` object combines event content, visual theme, selected template and layout proposition, embedded artwork, inspiration selections, schedule, CTA, venue, sponsors, AI controls, and output format.
- The same object is persisted to browser `localStorage`.

### Composition layer

- Three hard-coded template families exist: festival, program, and notice, with an additional hero-left composition.
- Three layout propositions provide normalized visual regions and select the rendering composition.
- Festival additionally has a landscape variant.
- Reusable SVG layer helpers render borders, image treatment, logo, schedule, QR code, footer, and wrapped text.
- Coordinates and capacity rules are embedded directly in `app.js`.

### Generative artwork layer

- The browser sends title, description, visual subject, style, aspect ratio, creative guidance, palette, selected layout, inspiration IDs, active content blocks, and schedule density.
- The server validates those fields and converts them into a constrained, text-free background prompt.
- OpenAI returns a base64 PNG, which becomes the selected background artwork.
- The model receives the presence and density of deterministic content blocks, but not their exact operational text.

### Deterministic rendering and export layer

- Exact text and operational details are composed as SVG in the browser.
- The live SVG is rasterized through a canvas and downloaded as PNG.
- This separation protects spelling, dates, contact details, QR data, and sponsor names from image-model text errors.

## Functional areas

- Event selection and event-to-draft mapping
- Flexible content editing
- Theme and output-format selection
- Embedded deity artwork and custom image upload
- AI background generation
- Program schedule editing
- CTA and QR generation
- Venue, sponsor, blessing, and branding composition
- Local draft persistence
- Live SVG preview and PNG export

## Current architectural constraints

- `app.js` combines state, UI handlers, API client code, layout policy, SVG primitives, templates, persistence, and export.
- Layout options are template names, not independently modeled layout specifications.
- Artwork roles are separated between final embedded assets and inspiration-only historical references.
- Event data and manual details are merged into one mutable object without provenance or validation stages.
