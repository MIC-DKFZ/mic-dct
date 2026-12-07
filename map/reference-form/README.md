# MAP reference form

A standalone, schema-driven form for MAP, Metadata for Aggregation and Provenance (see the repository root [README](../README.md)). It hardcodes no fields: it renders whatever `../map-schema.json` currently contains, including nested repeatable sections (composition, source datasets, overlap statements, processing steps, contributors) and conditional "Other" fields.

## Run it

```bash
npm install
npm run dev
```

Opens at `http://127.0.0.1:5180`. `npm run build` / `npm run preview` work the same way.

## How it stays in sync with the schema

`npm run dev` and `npm run build` both run `copy-schema.js` first, which copies the repository root's `map-schema.json` into `public/`. That copy is gitignored — the root file is the only source of truth, so editing the schema and restarting the dev server is all that's needed to see the form reflect the change.

## What's here

- `src/App.vue` — the page: fetches the schema, tracks form state, validates, and renders the generated JSON profile (with download / load-from-file).
- `src/components/SchemaField.vue` — the generic, recursive renderer: one component handles every field type (object, array, enum, string, integer, date) and every nesting depth, driven entirely by the schema.
- `src/utils/schemaConditions.js` — implements the `x-visible-if` extension (e.g. "show this field only when `license` equals `Custom / Other`").
- `src/composables/useFileDrop.js` — drag-and-drop support for loading a saved profile.
- `src/style.css` — a plain, dependency-free stylesheet (no UI framework required to adopt this).
