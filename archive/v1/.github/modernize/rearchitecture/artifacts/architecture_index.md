## Implementation Guide

This index is not the full contract. Do not implement from this file alone; follow the artifact paths below.

### Global artifacts

- `unit_graph.yaml`
  - Who reads: all implementation workers.
  - Use for: runtime units, entry points, dependencies, exported signatures, and shared references.
  - How to consume: find the assigned unit and follow its source anchors and dependencies. Source anchors document behavior; they are not automatically rewrite targets.
- `wire_contracts.yaml`
  - Who reads: workers changing browser/server or server/OpenAI communication.
  - Use for: HTTP request, response, and error contracts.
  - How to consume: filter contracts where `unit` matches the assigned unit.
- `shared_modules.yaml`
  - Who reads: workers changing code shared by runtime units.
  - Use for: shared-module ownership and field whitelists.
  - How to consume: filter rows where `used_by_units` includes the assigned unit. The current registry is empty.
- `cross_unit_state.yaml`
  - Who reads: workers changing implicit state transfer.
  - Use for: storage, session, cookie, or other state passed outside explicit interfaces.
  - How to consume: filter flows where `writer.unit` or `reader.unit` matches the assigned unit. The current registry is empty because browser/server communication is explicit HTTP.
- `project-structure.md`
  - Use for: current functional domains, layers, entry points, and repository layout.
- `tech-stack.md`
  - Use for: current language, runtime, dependency, and configuration constraints.
- `data-model.md`
  - Use for: current Event, FlyerDraft, ScheduleItem, Theme, Artwork, and generation request shapes.

### Unit: flyer-editor-page

- External trigger: browser page `GET /`.
- Must read:
  - `units/flyer-editor-page/behavior.yaml` for editor, draft, rendering, generation, and export behavior.
  - `units/flyer-editor-page/bindings.yaml` for DOM, script, storage, and local API bindings.
  - `units/flyer-editor-page/unit_decomposition.yaml` for advisory split candidates only; `commit: false`.
- Relevant global rows:
  - `wire_contracts.yaml` rows for `flyer-editor-page`.
  - No current shared-module, cross-unit-state, or seam rows.
- Before DONE report: list artifacts read, implemented `must_preserve` items, unresolved or deferred contracts, and test/build/runtime evidence.

### Unit: local-flyer-service

- External trigger: loopback HTTP surface serving static files, `GET /api/health`, and `POST /api/generate-artwork`.
- Must read:
  - `units/local-flyer-service/behavior.yaml` for serving, validation, rate limiting, provider calls, and error behavior.
  - `units/local-flyer-service/bindings.yaml` for routes and environment configuration.
  - `units/local-flyer-service/unit_decomposition.yaml` for advisory split candidates only; `commit: false`.
- Relevant global rows:
  - `wire_contracts.yaml` rows for `local-flyer-service`.
  - No current shared-module, cross-unit-state, or seam rows.
- Before DONE report: list artifacts read, implemented `must_preserve` items, unresolved or deferred contracts, and test/build/runtime evidence.
