import html
import json
from datetime import datetime, timezone

from .ptable import by_symbol


def _fmt(x, nd=4):
    if x is None:
        return "—"
    if x == 0:
        return "0"
    ax = abs(x)
    if ax >= 1000 or ax < 0.001:
        return f"{x:.3e}"
    return f"{x:.{nd}f}".rstrip("0").rstrip(".")


def _log_shade(mass, max_mass):
    if not mass or mass <= 0 or max_mass <= 0:
        return 0.0
    import math
    lo, hi = math.log10(max_mass) - 6.0, math.log10(max_mass)
    frac = (math.log10(mass) - lo) / (hi - lo) if hi > lo else 0.0
    return max(0.0, min(1.0, frac))


def _cell_style(mass, max_mass, is_crm, is_srm):
    frac = _log_shade(mass, max_mass)
    r = int(230 - 190 * frac)
    g = int(238 - 150 * frac)
    b = int(255 - 90 * frac)
    border = "3px solid #c0392b" if is_srm else ("3px solid #e67e22" if is_crm else "1px solid #b8c4d0")
    return f"background: rgb({r},{g},{b}); border: {border};"


def render_periodic_table(element_masses_g, crm_info):
    table = by_symbol()
    max_mass = max([m for m in element_masses_g.values() if m > 0], default=1.0)
    cells = {}
    for el, info in table.items():
        mass = element_masses_g.get(el, 0.0)
        is_crm = crm_info["elements"].get(el, {}).get("crm", False)
        is_srm = crm_info["elements"].get(el, {}).get("srm", False)
        style = _cell_style(mass, max_mass, is_crm, is_srm)
        title = f"{info['name']} ({el}): {_fmt(mass)} g"
        if is_srm:
            title += " — SRM (Annex I)"
        elif is_crm:
            title += " — CRM (Annex II)"
        mass_txt = f'<div class="mass">{_fmt(mass, 6)}</div>' if mass > 0 else ""
        if is_srm and is_crm:
            badge = '<span class="badge srm">S</span><span class="badge crm">C</span>'
        elif is_srm:
            badge = '<span class="badge srm">S</span>'
        elif is_crm:
            badge = '<span class="badge crm">C</span>'
        else:
            badge = ""
        cells[(info["period"], info["group"])] = (
            f'<div class="cell" style="{style}" title="{html.escape(title)}">'
            f'<div class="num">{info["number"]}</div>'
            f'<div class="sym">{el}{badge}</div>{mass_txt}</div>'
        )
    rows_html = []
    for period in range(1, 10):
        row = []
        for group in range(1, 19):
            row.append(cells.get((period, group), '<div class="cell empty"></div>'))
        rows_html.append("".join(row))
    grid = "".join(f'<div class="prow">{r}</div>' for r in rows_html)
    return grid


def _table(headers, rows):
    th = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    trs = []
    for r in rows:
        tds = "".join(f"<td>{c if isinstance(c, str) and c.startswith("<") else html.escape(str(c))}</td>" for c in r)
        trs.append(f"<tr>{tds}</tr>")
    return f"<table><thead><tr>{th}</tr></thead><tbody>{''.join(trs)}</tbody></table>"


def render_report(results, title="PCB Critical Raw Materials Report"):
    comp_rows = [
        [c["label"], c["variant"], c["count"], _fmt(c["unit_mass_g"]), _fmt(c["total_g"])]
        for c in results["components"]
    ]
    el_rows = []
    for el, e in results["elements"].items():
        el_rows.append([
            el,
            _fmt(e["mass_g"]),
            _fmt(e.get("value_usd"), 2) if e.get("value_usd") is not None else "—",
            _fmt(e.get("co2e_kg"), 4) if e.get("co2e_kg") is not None else "—",
            '<span class="badge srm">SRM</span><span class="badge crm">CRM</span>' if e.get("srm") and e.get("crm") else ('<span class="badge srm">SRM</span>' if e.get("srm") else ('<span class="badge crm">CRM</span>' if e.get("crm") else "")),
        ])
    crm_rows = [
        [el, e["annex_II_entry"] or "", e["annex_I_entry"] or "", _fmt(e["mass_kg"] * 1000.0)]
        for el, e in results["crm"]["elements"].items() if e["crm"]
    ]
    src_rows = [
        [r.get("component", ""), r.get("element", ""), _fmt(r.get("wt_pct", 0)), r.get("spec", ""),
         r.get("source", ""), r.get("method", ""), r.get("year", ""), r.get("confidence", ""),
         f'<a href="{html.escape(str(r.get("url", "")))}">{html.escape(str(r.get("url", "")))[:40]}</a>' if r.get("url") else ""]
        for r in results.get("composition_rows", [])
    ]
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    doc = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>
body {{ font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif; margin: 2rem; color: #1c2833; }}
h1 {{ border-bottom: 3px solid #2c3e50; padding-bottom: .3rem; }}
h2 {{ margin-top: 2rem; color: #2c3e50; }}
.kpis {{ display: flex; gap: 1rem; flex-wrap: wrap; margin: 1rem 0; }}
.kpi {{ background: #f4f6f8; border: 1px solid #d5dce4; border-radius: 8px; padding: .8rem 1.2rem; min-width: 12rem; }}
.kpi .v {{ font-size: 1.4rem; font-weight: 700; }}
.kpi .l {{ color: #5d6d7e; font-size: .85rem; }}
table {{ border-collapse: collapse; margin: 1rem 0; font-size: .9rem; }}
th, td {{ border: 1px solid #ccd3da; padding: .35rem .6rem; text-align: right; }}
th {{ background: #2c3e50; color: #fff; text-align: left; }}
td:first-child {{ text-align: left; }}
.pwrap {{ overflow-x: auto; }}
.pgrid {{ display: inline-block; min-width: 1150px; }}
.prow {{ display: flex; }}
.cell {{ width: 58px; height: 58px; margin: 1px; border-radius: 4px; padding: 2px 4px; box-sizing: border-box; font-size: .68rem; }}
.cell .num {{ font-size: .55rem; color: #34495e; }}
.cell .sym {{ font-weight: 700; font-size: .85rem; }}
.cell .mass {{ font-size: .55rem; word-break: break-all; }}
.cell.empty {{ background: transparent; border: none; }}
.badge {{ font-size: .55rem; font-weight: 700; padding: 0 2px; border-radius: 3px; color: #fff; }}
.badge.crm {{ background: #e67e22; }}
.badge.srm {{ background: #c0392b; }}
.legend span {{ margin-right: 1rem; font-size: .85rem; }}
.meta {{ color: #5d6d7e; font-size: .8rem; }}
</style>
</head>
<body>
<h1>{html.escape(title)}</h1>
<p class="meta">Generated {generated} · composition source: {html.escape(results['composition_source'])} · prices: USGS MCS 2025 (2024 avg) · CO2e: Nuss &amp; Eckelman 2014 SI Table S38 · CRM/SRM: Reg. (EU) 2024/1252 Annex I/II</p>
<div class="kpis">
  <div class="kpi"><div class="v">{_fmt(results['totals']['mass_g'], 3)} g</div><div class="l">Total detected mass</div></div>
  <div class="kpi"><div class="v">{_fmt(results['totals']['crm_g'], 5)} g</div><div class="l">CRM mass (Annex II, 34 CRMs)</div></div>
  <div class="kpi"><div class="v">{_fmt(results['totals']['srm_g'], 5)} g</div><div class="l">SRM mass (Annex I, 17 SRMs)</div></div>
  <div class="kpi"><div class="v">${_fmt(results['totals']['value_usd'], 2)}</div><div class="l">Contained metal value (USGS MCS 2025)</div></div>
  <div class="kpi"><div class="v">{_fmt(results['totals']['co2e_kg'], 4)} kg</div><div class="l">Cradle-to-gate CO2e (Nuss &amp; Eckelman 2014 S38)</div></div>
</div>
<h2>Periodic table of contained elements</h2>
<p class="legend"><span><span class="badge crm">C</span> critical raw material (Annex II, 34 CRMs)</span><span><span class="badge srm">S</span> strategic raw material (Annex I, 17 SRMs — a subset of the CRMs)</span><span>cell shade ∝ log₁₀ mass</span></p>
<div class="pwrap"><div class="pgrid">{render_periodic_table(results['elements_mass_g'], results['crm'])}</div></div>
<h2>Detected components (bbox picks size variant; mass is the weighed variant mass)</h2>
{_table(["Component", "Variant", "Count", "Unit mass (g)", "Total (g)"], comp_rows)}
<h2>Element inventory</h2>
{_table(["Element", "Mass (g)", "Value (USD)", "CO2e (kg)", "Status"], el_rows)}
<h2>EU critical / strategic raw materials (Reg. (EU) 2024/1252)</h2>
{_table(["Element", "Annex II CRM entry", "Annex I SRM entry", "Mass (g)"], crm_rows)}
<h2>Composition provenance (literature vs SEM-EDX)</h2>
{_table(["Component", "Element", "wt%", "spec", "source", "method", "year", "confidence", "url"], src_rows)}
</body>
</html>"""
    return doc


def write_report(results, path, title="PCB Critical Raw Materials Report"):
    doc = render_report(results, title=title)
    with open(path, "w", encoding="utf-8") as f:
        f.write(doc)
    return path
