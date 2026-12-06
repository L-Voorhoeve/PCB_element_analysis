import csv
import os

import scripts.web_images as wi

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_search_queries_cover_pipeline_labels():
    from pcb_crm.live import load_class_map
    cmap = load_class_map()
    labels = set(cmap.values())
    missing = labels - set(wi.SEARCH_QUERIES)
    assert missing == set()


def test_manifest_roundtrip(tmp_path):
    out = tmp_path / "web"
    manifest = out / "manifest.csv"
    out.mkdir()
    rows = [{"class_label": "mlcc", "query": "q", "image_url": "http://x/y.jpg", "local_path": "p.jpg", "sha1": "abc", "status": "pending", "notes": ""}]
    with open(manifest, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=wi.FIELDS)
        w.writeheader()
        w.writerows(rows)
    rows2 = fetch_manifest = None
    with open(manifest, newline="", encoding="utf-8") as f:
        loaded = list(csv.DictReader(f))
    assert loaded[0]["class_label"] == "mlcc"
    assert loaded[0]["status"] == "pending"
