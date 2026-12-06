import argparse
import csv
import hashlib
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from pcb_crm.live import load_class_map

SEARCH_QUERIES = {
    "mlcc": ["SMD ceramic capacitor 0603 MLCC product photo", "MLCC chip capacitor Murata product image", "0402 ceramic capacitor SMD datasheet image"],
    "resistor": ["SMD chip resistor 0603 product photo", "chip resistor 0805 datasheet image"],
    "ic": ["SOIC-8 IC package top view photo", "QFP-32 IC package image", "QFN16 package photo"],
    "oscillator": ["SMD crystal oscillator 3225 top view", "quartz crystal oscillator HC-49 SMD photo"],
    "aluminium_film_capacitor": ["film capacitor MKT product photo", "through hole film capacitor image"],
    "aluminium_electrolytic": ["aluminium electrolytic capacitor radial product photo"],
    "tantalum_capacitor": ["SMD tantalum capacitor product image"],
    "coil": ["SMD inductor 0805 product photo", "power inductor SMD image"],
    "diode": ["SMD diode SOD-123 package photo", "SMD diode marking top view"],
    "varistor": ["SMD varistor product photo", "ZnO varistor disc image"],
    "shielded": ["shielded SMD inductor metal can photo"],
    "connector": ["pin header 2.54mm product photo", "USB-C connector SMD top view"],
}

FIELDS = ["class_label", "query", "image_url", "local_path", "sha1", "status", "notes"]


def _fetch(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (pcb-crm-research)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def search_commons(query, limit=10):
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search"
           f"&gsrsearch={urllib.parse.quote(query + ' filetype:bitmap')}&gsrnamespace=6&gsrlimit={limit}"
           "&prop=imageinfo&iiprop=url|size&iiurlwidth=800")
    data = json.loads(_fetch(api))
    out = []
    for page in (data.get("query", {}).get("pages", {}) or {}).values():
        for ii in page.get("imageinfo", []):
            if ii.get("width", 0) >= 200:
                out.append(ii.get("thumburl") or ii.get("url"))
    return out


def search_duckduckgo(query, limit=10):
    html = _fetch("https://duckduckgo.com/?q=" + urllib.parse.quote(query + " images"))
    m = re.search(r'vqd="([\d-]+)"', html.decode("utf-8", "ignore"))
    if not m:
        return []
    vqd = m.group(1)
    api = f"https://duckduckgo.com/i.js?l=us-en&o=json&q={urllib.parse.quote(query)}&vqd={vqd}"
    data = json.loads(_fetch(api))
    return [r["image"] for r in data.get("results", [])[:limit] if r.get("image")]


def fetch(out_dir, queries=None, limit_per_query=10, backend="duckduckgo"):
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "manifest.csv")
    rows = []
    if os.path.exists(manifest_path):
        with open(manifest_path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    known = {r["sha1"] for r in rows if r.get("sha1")}
    searcher = search_duckduckgo if backend == "duckduckgo" else search_commons
    queries = queries or SEARCH_QUERIES
    for label, qs in queries.items():
        folder = os.path.join(out_dir, label)
        os.makedirs(folder, exist_ok=True)
        for q in qs:
            try:
                urls = searcher(q, limit_per_query)
            except Exception as e:
                print(f"[warn] search failed for {q!r}: {e}")
                continue
            for u in urls:
                try:
                    blob = _fetch(u)
                except Exception:
                    continue
                if len(blob) < 5000:
                    continue
                sha = hashlib.sha1(blob).hexdigest()
                if sha in known:
                    continue
                known.add(sha)
                ext = os.path.splitext(urllib.parse.urlparse(u).path)[1] or ".jpg"
                if ext.lower() not in (".jpg", ".jpeg", ".png", ".webp"):
                    ext = ".jpg"
                path = os.path.join(folder, sha[:16] + ext)
                with open(path, "wb") as f:
                    f.write(blob)
                rows.append({"class_label": label, "query": q, "image_url": u, "local_path": path, "sha1": sha, "status": "pending", "notes": ""})
                print(f"saved {label}: {path}")
    with open(manifest_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    return rows


def approve(out_dir, class_map_path=None):
    import cv2
    manifest_path = os.path.join(out_dir, "manifest.csv")
    with open(manifest_path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    cmap = load_class_map(class_map_path)
    pending = [r for r in rows if r["status"] == "pending"]
    print(f"{len(pending)} pending images. Keys: y=approve n=reject s=skip q=quit")
    approved_dir = os.path.join(out_dir, "approved")
    os.makedirs(approved_dir, exist_ok=True)
    for r in pending:
        img = cv2.imread(r["local_path"])
        if img is None:
            r["status"] = "rejected"
            r["notes"] = "unreadable"
            continue
        label = cmap.get(r["class_label"], r["class_label"])
        disp = img.copy()
        cv2.putText(disp, f"{r['class_label']} -> {label}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
        cv2.imshow("approve? y/n/s/q", disp)
        key = cv2.waitKey(0) & 0xFF
        if key == ord("q"):
            break
        if key == ord("s"):
            continue
        r["status"] = "approved" if key == ord("y") else "rejected"
        if r["status"] == "approved":
            dst = os.path.join(approved_dir, f"{r['class_label']}__{os.path.basename(r['local_path'])}")
            with open(r["local_path"], "rb") as fi, open(dst, "wb") as fo:
                fo.write(fi.read())
            r["notes"] = dst
    cv2.destroyAllWindows()
    with open(manifest_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)
    n = sum(1 for r in rows if r["status"] == "approved")
    print(f"done. approved={n} rejected={sum(1 for r in rows if r['status']=='rejected')} pending={sum(1 for r in rows if r['status']=='pending')}")
    return rows


def export_yolo_labels(out_dir, model_path=None):
    rows = []
    manifest_path = os.path.join(out_dir, "manifest.csv")
    with open(manifest_path, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r["status"] == "approved"]
    cmap = load_class_map()
    labels = sorted(set(cmap.get(r["class_label"], r["class_label"]) for r in rows))
    out_labels = os.path.join(out_dir, "yolo_labels")
    os.makedirs(out_labels, exist_ok=True)
    with open(os.path.join(out_dir, "classes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(labels))
    for r in rows:
        if model_path:
            continue
        img_path = r["notes"] if r.get("notes") else r["local_path"]
        stem = os.path.splitext(os.path.basename(img_path))[0]
        with open(os.path.join(out_labels, stem + ".txt"), "w", encoding="utf-8") as f:
            f.write("")
    print(f"approved images: {len(rows)}; classes.txt written to {out_dir}; run your detector/SAM on approved/ to fill labels")
    return labels


def main(argv=None):
    parser = argparse.ArgumentParser(prog="web-images", description="Fetch web images per component class and approve them human-in-the-loop")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("fetch", help="search and download images per class")
    p.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "web_images"))
    p.add_argument("--limit", type=int, default=10, help="max images per query")
    p.add_argument("--backend", default="duckduckgo", choices=["duckduckgo", "commons"])
    p.add_argument("--classes", default=None, help="comma-separated class labels to fetch (default: all)")
    a = sub.add_parser("approve", help="interactive approval of pending images")
    a.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "web_images"))
    e = sub.add_parser("export", help="write classes.txt for approved images")
    e.add_argument("--out", default=os.path.join(os.path.dirname(__file__), "..", "data", "web_images"))
    args = parser.parse_args(argv)
    if args.command == "fetch":
        qs = SEARCH_QUERIES
        if getattr(args, "classes", None):
            keep = set(args.classes.split(","))
            qs = {k: v for k, v in SEARCH_QUERIES.items() if k in keep}
        rows = fetch(args.out, queries=qs, limit_per_query=args.limit, backend=args.backend)
        print(f"manifest: {len(rows)} images")
    elif args.command == "approve":
        approve(args.out)
    else:
        export_yolo_labels(args.out)


if __name__ == "__main__":
    main()
