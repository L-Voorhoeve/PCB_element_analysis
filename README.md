# PCB_element_analysis — pcb_crm

Pipeline that turns **YOLO object detections on PCB images** into a critical-raw-materials (CRM) assessment with an HTML report containing a periodic table.

## Pipeline stages

1. **YOLO detections → per-size-variant weighed masses.** Each detection (`label` + `bbox`) selects the closest **size variant** of that component class from `pcb_crm/data/component_variants.json`. The bounding box **only picks the variant** — it never scales the mass. The variant's **weighed mass** (scale measurement, grams) times the detection count gives the component mass.
2. **Composition from `components.xlsx`.** Sheets:
   - `experimental` **overrides** `literature` per (component, element).
   - Within the winning rows, spec-level rows are **averaged**, preferring rows with `spec = interior` when present.
   - `--normalize` optionally rescales each component to **100 wt%**.
   - Component mass × wt% → element masses (kg).
3. **EU CRM/SRM mass** — Regulation (EU) 2024/1252 (Critical Raw Materials Act): **Annex I** = 17 strategic raw materials (SRMs), **Annex II** = 34 critical raw materials (CRMs), mapped to element symbols in `pcb_crm/data/eu_crm_annex.json`.
4. **Value** — USGS *Mineral Commodity Summaries 2025* (2024 annual average prices), `pcb_crm/data/usgs_mcs2025_prices.json`, converted to USD/kg (troy oz, lb, tonne units supported).
5. **Cradle-to-gate CO₂e** — Nuss & Eckelman (2014) *Life Cycle Assessment of Metals: A Scientific Synthesis*, PLoS ONE 9(7):e101298, SI **Table S38** (kg CO₂-eq per kg element, 2008 supply-mix weighted), `pcb_crm/data/nuss_eckelman_s38.json`.
6. **HTML report** — `report.html` with a full periodic table: cell shade ∝ log₁₀ contained mass, CRM (orange border / "C") and SRM (red border / "S") badges, KPI cards, component and element tables.

## Usage

```bash
pip install -r requirements.txt
python scripts/make_components_xlsx.py        # regenerate data/components.xlsx
python -m pcb_crm run \
  --detections examples/detections.json \
  --components data/components.xlsx \
  --out output [--normalize]
```

Outputs: `output/results.json` and `output/report.html`. Or run the demo: `python examples/run_demo.py`.

### Detections JSON format

```json
{"detections": [{"image": "pcb_top.jpg", "label": "resistor", "confidence": 0.91, "bbox": [x, y, w, h]}]}
```

`bbox` is `[x, y, width, height]` in pixels; it is matched against the variant pixel dimensions to pick the size variant only.

### components.xlsx format

Sheets `literature` and `experimental`, columns: `component, element, wt_pct, spec, source`. `spec` values such as `interior` / `surface` / `bulk`; `interior` is preferred, otherwise spec-level rows are averaged.

The `experimental` sheet is populated from the SEM-EDX measurements in `data/Element_analysis_PCB-components.xlsx` (sheet `SEM-EDX_results`) by `scripts/import_sem_edx.py`, which parses the hierarchical layout (component → specification of finding → element/mass-percentage pairs), normalizes mass fractions to wt%, and maps component names onto the pipeline labels (`mlcc`, `ic`, `resistor`, `connector`, ...). Regenerate everything with `python scripts/make_components_xlsx.py`; refresh only the experimental sheet with `python scripts/import_sem_edx.py`.

The `literature` sheet combines the built-in datasheet-style rows with **`data/literature_composition.csv`**, a traceable literature table (one row per component/element with `source`, `url`, `year`, `method`, `confidence`) drawn from LCA databases (ecoinvent), IPC-1752-style material declarations, alloy specifications (e.g. Kovar Fe–Ni–Co for oscillator cans), and academic WEEE characterization. Every composition value used in a run is listed with its provenance in the HTML report under "Composition provenance". The full future component taxonomy (25 classes) lives in `Component_classes(future)` of the source workbook and is mapped to pipeline labels in `pcb_crm/data/class_map.json`.

## Live detection app (YOLOv26 @1280 + SAHI)

`pcb_crm/live.py` integrates a YOLOv26 model (e.g. `best_1280.pt`, 1280 px input) with SAHI sliced inference (512×512 slices, 0.1 overlap) and the material database. On each captured frame (SPACE in camera mode) it shows a window with the detected component names/counts and an estimate of the materials present (element masses, CRM/SRM, value, CO₂e).

```bash
pip install -r requirements-live.txt
python -m pcb_crm.live --model best_1280.pt --camera 1 --components data/components.xlsx --normalize
# each SPACE capture saves annotated.png, materials.png, results.json and report.html to --out (default output/live)
python -m pcb_crm.live --model best_1280.pt --image pcb.jpg --out output/live --show --normalize   # single image
```

Model class names are mapped to pipeline component labels via `pcb_crm/data/class_map.json` (MLCC→`mlcc`, Resistor→`resistor`, IC/MOSFET/Transistor→`ic`, ...). Masses: if a component has size variants, the bbox picks the variant (weighed mass); otherwise the typical datasheet-average `typical_mass_g` from `component_variants.json` is used until scale weights are available.

## Box → semantic segmentation (SAM/SAM2)

`pcb_crm/segment.py` converts hand-drawn bounding-box annotations into semantic segmentation masks using box-prompted SAM2 (or original SAM), following the SAMIC approach for IC/PCB imagery (IEEE 10902875).

```bash
pip install git+https://github.com/facebookresearch/sam2.git   # or: pip install segment-anything
python -m pcb_crm.segment --images pcb_images/ --boxes annotations.json --out output/seg \
  --checkpoint sam2_hiera_tiny.pt --model-cfg sam2_hiera_tiny.yaml --model-type sam2
# annotations.json: [{"image": "pcb1.jpg", "class_name": "Ceramic Capacitor", "bbox": [x1,y1,x2,y2]}, ...]
# outputs: labels/*.txt (YOLO-seg polygons), masks/*.png (color-indexed per class), classes.txt, summary.json
```

Class names are mapped through `class_map.json` like the live app. Masks can later refine size-variant picking (mask area vs bbox).

## Harvesting web images per component class (with human approval)

`scripts/web_images.py` implements keyword-based image harvesting per class + human-in-the-loop approval:

```bash
python scripts/web_images.py fetch --out data/web_images --limit 10            # search & download per class, manifest.csv with url/sha1/status
python scripts/web_images.py approve --out data/web_images                    # show each pending image + class; y=approve n=reject s=skip q=quit
python scripts/web_images.py export --out data/web_images                     # classes.txt for approved images
```

Approved images land in `data/web_images/approved/<class>/`. Run your YOLOv26/SAHI detector (or `pcb_crm.segment` with SAM box prompts) on `approved/` to generate boxes/masks, then merge with your hand annotations.

Search precision & licensing: queries in `SEARCH_QUERIES` are site-restricted (digikey/mouser/octopart/commons) with exclusion terms (`-boxing`, `-map`, ...) to avoid junk. By default only **openly licensed** images are kept (CC0, PDM, CC-BY, CC-BY-SA via Openverse and Wikimedia Commons); the license and source page are recorded per image in `manifest.csv`. Bing/DuckDuckGo are only used as fallback, and their unlicensed results are skipped unless you pass `--allow-unlicensed`. Backends: `--backend auto` (openverse → commons → bing → duckduckgo), or force one with e.g. `--backend commons`.

## Tests

```bash
python -m pytest tests -q
```

## FAIR compliance

Assessed against the FAIR principles for research software (Garcia et al., Sci. Data 9:622, 2022, doi:10.1038/s41597-022-01710-x):

- **Findable**: public GitHub repo with rich metadata (`CITATION.cff`, `codemeta.json`); to get a persistent identifier (DOI), archive a release on Zenodo and add the DOI badge here.
- **Accessible**: retrievable over standard HTTPS; metadata files remain even if the repo moves.
- **Interoperable**: Python + JSON/CSV/XLSX data files (machine-readable); all reference data carry source/DOI; CLI + importable package API.
- **Reusable**: MIT `LICENSE`, versioned `pyproject.toml`, pinned-minimum `requirements*.txt`, test suite (`python -m pytest tests -q`), provenance recorded per data row (SEM-EDX source workbook, literature CSV with url/license, USGS/EU/LCA sources).

## References

- Regulation (EU) 2024/1252, Annex I (17 SRMs) and Annex II (34 CRMs), OJ L, 3.5.2024 — EUR-Lex.
- USGS Mineral Commodity Summaries 2025 (ver. 1.2, March 2025), doi:10.3133/mcs2025 — 2024 annual average prices.
- Nuss P, Eckelman MJ (2014), PLoS ONE 9(7): e101298, Supporting Information S1, Table S38 — cradle-to-gate GWP per kg element.
