# Research and environment limitations (honest record)

1. **No full-text reading.** Papers were accessed at abstract/metadata level (publisher indexes, DOAJ, Crossref, British Library, OUCI, arXiv listings). None were read end to end.
2. **Pending verification.** Papers 7–15 of the brief (TFT, XGBoost, LightGBM, Isolation Forest, SHAP, ReAct, AutoGen, RAG, Hidden Technical Debt) are listed from established prior knowledge and marked `PENDING` in `research_matrix.csv`. Verify titles/authors/venues before using `references.bib` in a publication.
3. **GitHub API blocked.** Repository existence was checked with `git ls-remote`; eight domain repos were shallow-cloned and READMEs/licences read. Stars, activity and issues were not collected.
4. **Datasets not downloadable.** Kaggle (`www.kaggle.com`) and UCI (`archive.ics.uci.edu`) were blocked by the sandbox network allowlist. Therefore:
   - all results in this repository were produced on the **synthetic Olist-schema sample** (`Provenance.SYNTHETIC_SAMPLE`);
   - a copy of the Olist CSVs found inside a third-party GitHub repo was deliberately **not** used (mirror of a blocked source, unclear licence chain);
   - M5, Store Sales, Favorita, Online Retail II, DataCo, BPI 2017/2019 were **not integrated**. They are documented in `docs/datasets.md` as separate-experiment candidates (never to be merged with Olist as if one company).
5. **Licensing finding.** PM4Py is AGPL-3.0 → optional extra; the core uses its own pandas implementation of DFG/conformance.
6. **Competitors.** Only public pages/search excerpts; Siemens Xcelerator and SAP Signavio were not opened.
7. **LinkedIn / ResearchGate / Google Scholar / IEEE full text** were not used (login walls / not needed after index verification).
8. **Next action:** run `python scripts/download_data.py` on a machine with Kaggle credentials, then `make train bench` to regenerate every metric on real Olist data.
