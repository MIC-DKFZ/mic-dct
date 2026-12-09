<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="assets/mic-dct-logo-dark.svg">
    <img src="assets/mic-dct-logo-light.svg" alt="MIC-DCT" width="420">
  </picture>
</p>

# Tools for Medical Image Computing Dataset Collections

[![arXiv](https://img.shields.io/badge/arXiv-2611.10144-B31B1B.svg)](https://arxiv.org/abs/2611.10144)&#160;
[![Website](https://img.shields.io/badge/website-mic--dct.dkfz.de-006BB4)](https://mic-dct.dkfz.de)&#160;
[![License](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](#license)

<sub>Copyright German Cancer Research Center (DKFZ) and contributors. Please make sure that your usage of this code is in compliance with its [license](LICENSE).</sub>

Public medical imaging datasets are often built from each other. The same scans show up in several of them, and
can end up in both your training and your test data without anyone noticing. [MIC-DCT](https://mic-dct.dkfz.de)
shows where public datasets overlap. This repository holds its two tools: the **Duplicate Check** finds duplicates
that are already there, and **MAP** helps prevent them. With MAP, the creators of a dataset document which datasets
they reused, so that others can see the overlaps before they combine, train, or evaluate.

## Tools

| Tool | What it does | Website | Folder |
|---|---|---|---|
| **Duplicate Check** | Hashes your 3D images on your own computer and finds their duplicates in public datasets or within your own collection. Your images never leave your computer. | [Duplicate Check](https://mic-dct.dkfz.de/duplicate-check) | [`duplicate_check/`](duplicate_check/) |
| **MAP** (Metadata for Aggregation and Provenance) | A short JSON profile in which the creators of a dataset state which datasets they reused, what they changed, and what they know about overlaps and duplicates. | [MAP form](https://mic-dct.dkfz.de/metadata) | [`map/`](map/) |

Each folder has its own README with the details: [Duplicate Check](duplicate_check/README.md), [MAP](map/README.md).

## Updates

- **Duplicate Check, hash version 2:** we updated the Duplicate Check to a more resilient hash. Hashes of version 1
  cannot be compared with version 2: hash your images again with the current `generate_hash.py`.

## Quick start

**Duplicate Check:** hash a dataset and upload the CSV file in the
[Duplicate Check](https://mic-dct.dkfz.de/duplicate-check) to see in which public datasets your images appear.

```bash
git clone https://github.com/MIC-DKFZ/mic-dct.git && cd mic-dct
uv sync
uv run duplicate_check/generate_hash.py --batch my_dataset/     # -> my_dataset_hashes_4096.csv
```

**MAP:** fill in a profile in the [MAP form](https://mic-dct.dkfz.de/metadata) and publish the JSON file with your
dataset. To run the form locally (needs [Node.js](https://nodejs.org)):

```bash
cd map/reference-form
npm install
npm run dev
```

## Repository layout

```
mic-dct/
├── duplicate_check/        Duplicate Check (Python)
│   ├── generate_hash.py    hash one image or one dataset, for the website
│   ├── hash_collection.py  hash a collection of datasets
│   ├── find_pairs.py       find the duplicate pairs among the hashes
│   └── README.md
├── map/                    MAP, a copy of the MAP repository (see below)
│   ├── map-schema.json     the schema
│   ├── examples/           example profiles
│   ├── reference-form/     the form (Vue)
│   └── README.md
├── assets/                 logos
└── pyproject.toml          Python dependencies of the Duplicate Check
```

## MAP in this repository

Want to help us improve MAP? Its home is the
[MAP repository](https://codebase.helmholtz.cloud/hmc/hmc-hub-health/imaging-dataset-provenance-schema).
Questions, ideas and fixes are welcome there.

## Paper

The Duplicate Check, the dataset collection behind the website, what we found in it, and MAP are
described in our paper
[Dataset Collections: Challenges of Large-Scale Data Aggregation in 3D Medical Image Datasets](https://arxiv.org/abs/2611.10144)
(NeurIPS 2026, Track on Evaluations and Datasets). If you use this code, please cite this paper:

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

## Contact

For questions, issues, or collaborations, please contact
[yannick.kirchhoff@dkfz-heidelberg.de](mailto:yannick.kirchhoff@dkfz-heidelberg.de) or
[elisa.stegmeier@dkfz-heidelberg.de](mailto:elisa.stegmeier@dkfz-heidelberg.de). For MAP, see its
[maintainers](map/README.md#maintainers).

## License

Everything in this repository is licensed under the [Apache License 2.0](LICENSE). Logos are not
covered by this license.

## Acknowledgements

<p>
  <picture><source media="(prefers-color-scheme: dark)" srcset="assets/logos/dkfz-white.png"><img src="assets/logos/dkfz.png" alt="German Cancer Research Center (DKFZ)" height="50"></picture>
  &nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;
  <picture><source media="(prefers-color-scheme: dark)" srcset="assets/logos/hmc-white.svg"><img src="assets/logos/hmc.svg" alt="Helmholtz Metadata Collaboration (HMC)" height="50"></picture>
</p>

MIC-DCT is developed and maintained by the [Division of Medical Image Computing](https://www.dkfz.de/en/medical-image-computing)
at the [German Cancer Research Center](https://www.dkfz.de/en/), with the
[Helmholtz Metadata Collaboration](https://helmholtz-metadaten.de/), the
[Helmholtz Foundation Model Initiative](https://hfmi.helmholtz.de/), the
[Helmholtz Information & Data Science School for Health](https://www.hidss4health.de/), and
[Helmholtz Imaging](https://helmholtz-imaging.de/).
