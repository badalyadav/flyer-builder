# Tech Stack

## Language and runtime

- Browser application: HTML5, CSS, and plain JavaScript.
- Local service: CommonJS JavaScript on Node.js 20 or newer.
- Package manager/scripts: npm.

## Frameworks and libraries

- No browser framework, bundler, or component library.
- No server framework; the service uses Node's built-in `http`, `fs`, and `path` modules.
- QR rendering uses `qrcode-generator` 1.4.4 from jsDelivr.
- Fonts are loaded from Google Fonts: Cinzel and DM Sans.
- Image generation calls the OpenAI REST endpoint directly with built-in `fetch`.
- Tests use Node's built-in `node:test` and `node:assert/strict`.

## Runtime configuration

- `PORT`, defaulting to `8787`.
- `OPENAI_API_KEY`, loaded from process environment or the local `.env` file.
- The server host is fixed to `127.0.0.1`.

## Browser APIs

- `localStorage` for draft persistence.
- `FileReader` for custom images.
- SVG DOM and `XMLSerializer` for flyer composition.
- Canvas and object URLs for PNG export.
- `fetch` for local API calls.

## External interfaces

- OpenAI `POST https://api.openai.com/v1/images/generations`.
- Google Fonts.
- jsDelivr QR script.

## Existing constraints

- The Content Security Policy permits scripts only from self and jsDelivr, styles from self and Google Fonts, fonts from Google Fonts, images from self/data/blob, and connections only to self.
- The static server uses an explicit path allowlist.
- Request bodies are limited to 32 KiB.
- Artwork generation times out after 120 seconds.
- The local service permits five generation requests per 15-minute window.
- No database, ORM, authentication layer, build step, or dependency manifest entries are used.
