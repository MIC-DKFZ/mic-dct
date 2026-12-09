# MAP example: AbdomenCT-1K

Example MAP profile (schema 1.1) for [AbdomenCT-1K](https://github.com/JunMa11/AbdomenCT-1K)
(Ma et al., IEEE TPAMI 2022, [arXiv:2010.14808](https://arxiv.org/abs/2010.14808)).
File: [abdomenct-1k.map.json](abdomenct-1k.map.json).

**Compiled by the MIC-DCT maintainers from the paper, the GitHub README and our own image hashing.
The dataset creators did not provide or review it.**

## In short

AbdomenCT-1K combines five public CT datasets (LiTS, KiTS19, MSD Pancreas, MSD Spleen, NIH Pancreas-CT)
with 50 new scans into 1112 images, with four-organ labels for every case. The paper does not say whether
duplicates were checked (`unknown`). Our hash comparison found no image shared between the five sources,
for the 996 of 1112 images we hold. Licences differ per source (CC BY, CC BY-SA 4.0, CC BY-NC-SA 4.0), so
check each source before reuse.

## Where the content comes from

- Paper (Sec. 3.1, 3.2) and GitHub README: basic information, sources, licences, processing steps, contributors.
- MIC-DCT perceptual hashing (hash v2, Hamming distance up to 100): the overlap assessment.
