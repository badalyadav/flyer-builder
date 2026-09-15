# Data Model

The application has no database or ORM. Its data model consists of JavaScript objects, browser storage, generated event data, and HTTP JSON payloads.

## Event

Source: `data/calendar-events.generated.js`.

| Field | Current meaning |
|---|---|
| `id` | Stable event selection value |
| `title` | Event name |
| `date` | ISO calendar date |
| `category` | Festival, observance, vrat, or related category |
| `typeLabel` | Human-readable category label |
| `source` | Origin such as `panchang` |
| `sourceUrl` | Upstream reference URL |
| `featured` | Featured-event flag |
| `description` | Short event description |
| `venue` | Event venue; empty in the current snapshot |
| `tithi` | Panchang text |
| `icon` | Symbolic icon name |

The browser mapping also recognizes optional `registrationUrl`, `detailUrl`, and `websiteUrl`, although none occur in the current snapshot.

## FlyerDraft

Source: the `defaults` object and mutable `state` in `app.js`.

| Group | Fields |
|---|---|
| Event link | `eventId` |
| Layout/output | `template`, `layout`, `format` |
| Theme | `theme` |
| Core copy | `title`, `subtitle`, `date`, `eyebrow`, `description`, `notice` |
| Artwork | `artwork`, `artworkData`, `imagePosition`, `showLogo`, `inspirationIds` |
| CTA | `banner`, `qrUrl`, `qrLabel` |
| Venue/sponsors | `venue`, `sponsorLabel`, `sponsors`, `blessing` |
| Generation | `aiModel`, `aiStyle`, `aiSubject`, `aiGuidance` |
| Program | `schedule` |

The entire draft is serialized under local-storage key `rhtcc-flyer-studio-v1`. If the image makes storage fail, `artworkData` is omitted on the retry.

## ScheduleItem

| Field | Meaning |
|---|---|
| `time` | Free-text displayed time |
| `label` | Free-text program name |

A draft contains zero to five schedule items. Compact rendering displays at most three items; regular rendering displays at most five.

## Theme

Each theme is keyed by name and contains `dark`, `deep`, `accent`, `light`, `paper`, and `text` hexadecimal color values.

## Artwork

Built-in artwork has `id`, `label`, and `url`. A selected built-in image is loaded as a data URL. Uploaded and generated images are stored directly as `artworkData`.

Embedded artwork and inspiration references are separate catalogs. Inspiration references have `id`, `label`, `url`, and a text-only `direction`; selected IDs affect prompt direction and are never embedded in the output.

## Layout

Each layout proposition has `id`, `label`, `description`, and normalized visual `regions`. A region has percentage-based `x`, `y`, `width`, `height`, and a semantic role such as image, title, details, or footer.

## ArtworkGenerationRequest

| Field | Validation |
|---|---|
| `model` | Allowed model identifier, maximum 40 characters |
| `style` | One of five server-defined styles |
| `aspectRatio` | `portrait`, `landscape`, or `square` |
| `palette` | One of five server-defined palette identifiers |
| `layout` | One of three server-defined layout identifiers |
| `inspirationIds` | Up to three server-defined inspiration identifiers |
| `contentBlocks` | Allowed deterministic block identifiers |
| `scheduleItemCount` | Integer from zero through five |
| `title` | Required, maximum 70 characters |
| `description` | Optional, maximum 180 characters |
| `subject` | Required, maximum 60 characters |
| `guidance` | Optional, maximum 300 characters |

## ArtworkGenerationResponse

Success contains `imageDataUrl` and `requestId`. Errors contain `error` and may contain `requestId`. The API key is never returned.

## Relationships

- An Event may initialize one FlyerDraft.
- A FlyerDraft contains many ScheduleItems.
- A FlyerDraft selects one Theme, one template, one output format, and one active artwork.
- An ArtworkGenerationRequest can replace the active artwork with one generated image.
