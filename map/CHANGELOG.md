# MAP changelog

## 1.1 (2026-12-04)

Profiles now carry `map_version` `1.1`. The reference form tells users when they load a profile saved with another
version.

### New

- **`basic_information.reuse_status`** (`reused`, `none`, `unknown`): says explicitly whether other datasets were
  reused, so "original data, no sources" can be told apart from "not answered". `reused` needs at least one entry in
  `source_datasets`, and `none` means `source_datasets` stays empty.
- **Reference form:** checks the new "at least one of these fields" rules (see below) and shows which fields to fill
  in.

### Changed: fewer required fields

| Where | 1.0 | 1.1 |
|---|---|---|
| `basic_information` | `resource_type`, `title`, `identifier` | `title`, `reuse_status` |
| each `source_datasets` entry | `source_identifier` | `source_name` **or** `source_identifier` |
| each `processing_steps` entry | `description` | `step_label` **or** `description` |
| each `contributors` entry | `contributor_name`, `contributor_type` | `contributor_name` |
| `duplicate_handling` | `duplicates_removed` | unchanged |

A profile now needs only `title`, `reuse_status`, and `duplicates_removed` (see
[`examples/minimal_original_dataset.json`](examples/minimal_original_dataset.json)).

### Changed: license

The whole repository, including the schema, vocabularies, examples, documentation, and reference form, is now under
the [Apache License 2.0](LICENSE). Version 1.0 was published under CC BY 4.0 (schema, data, documentation) and MIT
(reference form).

### Compatibility

- Profiles that are complete under 1.0 stay valid, except for one thing: they have no `reuse_status`, which is now
  required. Add `reuse_status` to existing profiles (`reused` if `source_datasets` is filled in, otherwise `none` or
  `unknown`), and set `map_version` to `1.1`.
- The schema URL (`$id`) is unchanged.

## 1.0 (2026-11-09)

First public release.
