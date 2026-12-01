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

## Tests

```bash
python -m pytest tests -q
```

## References

- Regulation (EU) 2024/1252, Annex I (17 SRMs) and Annex II (34 CRMs), OJ L, 3.5.2024 — EUR-Lex.
- USGS Mineral Commodity Summaries 2025 (ver. 1.2, March 2025), doi:10.3133/mcs2025 — 2024 annual average prices.
- Nuss P, Eckelman MJ (2014), PLoS ONE 9(7): e101298, Supporting Information S1, Table S38 — cradle-to-gate GWP per kg element.
