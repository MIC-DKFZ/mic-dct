<img src="hmc-logo.png" alt="Helmholtz Metadata Collaboration" width="320">

#  MAP (Metadata for Aggregation and Provenance)

> A short, self-reported JSON profile that makes a dataset's reuse, overlaps, and duplicate handling explicit and comparable across medical imaging repositories — filled in by the people who created or curated the data, not detected automatically.

---

## Is this for you?

You're releasing a collection assembled from public imaging datasets. A researcher wants to know whether it includes cases from the test set they're about to use. Right now they'd have to piece that together from papers, supplements, and repository pages — if it's documented at all.

MAP gives dataset creators and curators a short JSON profile to publish alongside a release: which datasets you reused, which parts, what you changed, and what you know — or don't — about overlap and duplicate handling. It's a disclosure format you fill in yourself. MAP doesn't scan your data or detect anything automatically; it gives you a structured, consistent place to record what you already know or have checked, and a way to record uncertainty explicitly rather than leaving it unstated.

---

## Try MAP

- **Open the form:** <https://mic-dct.dkfz.de/metadata> — fill in what you know about one dataset or collection release.
- **See a completed profile:** [`examples/`](examples/) — example profiles showing the schema's shape.
- **Give feedback:** see [Feedback](#feedback) below — pick a one-sitting prompt for your role.

Workflow: fill in what you know, export the JSON, and publish it alongside your dataset record.

---

## Schema at a glance

<p align="center">
  <a href="docs/map-schema-diagram.svg"><img src="docs/map-schema-diagram.png" alt="The sections of a MAP profile and how they relate" width="900"></a>
</p>

One profile describes one dataset or collection release. Blue sections say what it is, teal where it comes from, orange what was checked, and purple who made it. Only `title`, `reuse_status` and `duplicates_removed` are required. Click the image for the full-size vector version.

---

## Why this matters

- Multi-path reuse: FLARE23 and DAP-Atlas both include AutoPET — train on one and evaluate on the other, and independence quietly breaks.
- Multi-hop reuse: AbdomenCT1k aggregates LiTS and KiTS19; LiTS also sits inside CT-ORG. Both are later folded into AbdomenAtlas1.1.
- Across one 565k-image collection, perceptual hashing alone finds a lower bound of 118k duplicate pairs spanning 136 of 253 datasets.
- This isn't anyone's documentation failing — no single dataset can see how it gets reused downstream; it only becomes visible once someone traces the whole collection.

The goal is not to describe images. The goal is to describe **datasets and collections** as traceable research objects.

---

## Design philosophy

The schema follows five principles:

1. **Minimal** – only essential fields
2. **Simple** – plain JSON Schema, no proprietary tooling required
3. **Structure-agnostic** – independent of folder naming or repository layout
4. **Traceability first** – provenance is the primary goal
5. **Adoptable** – easy for dataset creators and collection curators to fill in, and easy for other projects to integrate

---

## Repository layout

This repository follows a **schema + reference form** structure: the JSON Schema is the actual interoperable artifact other projects integrate against, and the reference form is an optional, ready-to-use UI for filling it in.

| Path | What it is |
|---|---|
| `map-schema.json` | **The canonical schema.** A JSON Schema (Draft 2020-12 compatible) describing the full MAP profile: basic information, composition (item counts/modality/body region), source datasets, duplicate handling, overlap assessment, processing steps, and DataCite-aligned contributors. |
| `reference-form/` | A small, standalone Vue 3 app that renders any schema following MAP's conventions into a usable form — with live validation, JSON export/import, and no fields hardcoded. It reads `map-schema.json` directly, so the form always reflects the current schema. See [`reference-form/`](reference-form/) for how to run it locally. |
| `examples/` | Example profiles in the current schema shape. |
| `controlled-vocabularies.json` | Documents the sourcing and definitions behind the modality / body-region controlled lists. Using a fixed vocabulary instead of free text is what makes modality and body region comparable across different datasets and collections — the whole point of this schema. Each term also carries a verified crosswalk to [RadLex](https://radlex.org/) (`radlex_rid`) and [DICOM](https://www.dicomstandard.org/) (`dicom_code`, per PS3.16 [CID 29](https://dicom.nema.org/medical/dicom/current/output/chtml/part16/sect_CID_29.html) and [CID 4031](https://dicom.nema.org/medical/dicom/current/output/chtml/part16/sect_CID_4031.html)) — the simple labels shown to users stay simple, but the mapping to those heavier standards is already there for later harmonization. Where no clean equivalent exists in one standard (e.g. DICOM has no single code for "PET-CT"; RadLex has none for "Angiography"), the field is `null` with a `mapping_note` explaining why, rather than a forced match. |

---

## Using the schema in your own project

The schema is a standard JSON Schema — validate against it with any JSON-Schema library (ajv, jsonschema, etc.) in any language. Two things worth knowing before integrating:

- **`x-visible-if`** is a non-standard extension used on a few fields (e.g. a custom-license text box that only applies when `license` is `"Custom / Other"`). Standard validators ignore unknown keywords, so the schema stays valid everywhere — but if you build your own UI, you'll want to replicate this conditional-visibility behavior yourself, or use the reference form, which already implements it.
- **Cross-field requirements are expressed with `dependentRequired`** (Draft 2020-12): a composition entry's `item_count_unit` is required once `item_count` is filled in, and a contributor's `name_identifier`/`name_identifier_scheme` are required together. Any conforming JSON Schema validator enforces these the same way the reference form does.

### Running the reference form locally

```bash
cd reference-form
npm install
npm run dev
```

See [`reference-form/package.json`](reference-form/package.json) for the full script list (`build`, `preview`). The form always loads the schema from the repository root — there's a single source of truth, never a hand-synced copy. The hosted version at <https://mic-dct.dkfz.de/metadata> runs the same code as part of DKFZ's dataset-provenance tooling; this repository is the canonical, standalone home for the schema so other projects can adopt it independently of that tool.

---

## Feedback

MAP is available for use, and we're especially interested in feedback tied to a real release rather than a general review of the schema. Pick whichever applies to you and open an issue in this repository — a redacted excerpt, a screenshot, or a few sentences is enough, you don't need to review the whole schema:

- **Dataset curator:** try filling in a profile for one release you know well. Which field made you guess? What did you have to put in notes because there was nowhere else to record it?
- **Researcher reusing data:** read a completed profile (yours, or one of the examples). Could you tell what was reused and whether overlap was checked? What would you still need to know before using this collection in a benchmark?
- **Repository / tooling engineer:** where would this JSON fit in your publication workflow? Which field would you struggle to populate or consume automatically?

---

## Intended audience

Dataset creators · repository curators · challenge organizers · researchers reusing public imaging data · metadata and FAIR data experts · tool builders integrating MAP into their own workflows.

---

## Status

**MAP 1.1 is available for use.** The schema in `map-schema.json` is the current version, and [`CHANGELOG.md`](CHANGELOG.md) lists what changed since 1.0. We're actively seeking feedback from dataset creators, curators, and researchers before the next revision — see [Feedback](#feedback) above.

---

## License

This repository is licensed under the [Apache License 2.0](LICENSE). It covers the schema, the controlled vocabularies, the examples, the documentation, and the reference form. Logos, such as the HMC logo, are not covered by this license.

---

## Citation

MAP is introduced in Section 4 of a broader paper on dataset collections, available on arXiv:

> **Dataset Collections: Challenges of Large-Scale Data Aggregation in 3D Medical Image Datasets**
> *NeurIPS 2026, Track on Evaluations and Datasets*
> [Yannick Kirchhoff](https://ykirchhoff.github.io/), [Saikat Roy](https://saikat-roy.github.io/), [Elisa Stegmeier](https://scholar.google.com/citations?user=DCVW-JYAAAAJ), [Hamideh Haghiri](https://orcid.org/0009-0006-7308-4235), et al. — [arXiv:2611.10144](https://arxiv.org/abs/2611.10144)

```bibtex
@misc{kirchhoff2026datasetcollectionschallengeslargescale,
      title={Dataset Collections: Challenges of Large-Scale Data Aggregation in 3D Medical Image Datasets}, 
      author={Yannick Kirchhoff and Saikat Roy and Elisa Stegmeier and Hamideh Haghiri and Constantin Ulrich and Maximilian Rouven Rokuss and Tassilo Wald and Karol Gotkowski and Benjamin Hamm and Raphael Stock and Nico Disch and Michael Baumgartner and Dimitrios Bounias and Anand Deshpande and Stefan Dinkelacker and Stefan Dvoretskii and Katharina Eckstein and Selen Erkan and Jessica Kächele and Kim-Celine Kahl and Balint Kovacs and Lucas Kulla and Moritz Langenberg and Philipp Schader and Stephen Schaumann and Dasha Trofimova and Shuhan Xiao and Sebastian Ziegler and David Zimmerer and Marco Nolden and Fabian Isensee and Klaus Maier-Hein and Ralf Floca},
      year={2026},
      eprint={2611.10144},
      archivePrefix={arXiv},
      primaryClass={eess.IV},
      url={https://arxiv.org/abs/2611.10144}, 
}
```

See also [`CITATION.cff`](CITATION.cff) for a machine-readable citation.

---

## Maintainers

- [Hamideh Haghiri](https://orcid.org/0009-0006-7308-4235)
- [Elisa Stegmeier](https://scholar.google.com/citations?user=DCVW-JYAAAAJ)

For questions or suggestions, please open an issue in this repository.
