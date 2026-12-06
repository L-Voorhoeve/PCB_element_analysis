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
    "mlcc": [
        '"MLCC" OR "ceramic capacitor" 0603 SMD site:digikey.com OR site:mouser.com OR site:octopart.com -boxing -sport',
        '"GRM" OR "C0G" ceramic chip capacitor 0603 product photo -boxing',
        'site:commons.wikimedia.org "ceramic capacitor" SMD chip',
    ],
    "resistor": [
        '"chip resistor" 0603 SMD " thick film" product photo site:digikey.com OR site:mouser.com -map -tablet',
        'site:commons.wikimedia.org SMD chip resistor 0603',
    ],
    "ic": [
        '"SOIC-8" package top view integrated circuit photo site:digikey.com OR site:commons.wikimedia.org',
        '"QFP-32" OR "QFN-16" IC package photo site:octopart.com OR site:commons.wikimedia.org',
    ],
    "oscillator": [
        '"crystal oscillator" 3225 SMD 16MHz photo site:digikey.com OR site:commons.wikimedia.org -watch',
        'site:commons.wikimedia.org quartz crystal oscillator HC-49',
    ],
    "aluminium_film_capacitor": [
        '"film capacitor" MKT MKP radial leads product photo site:mouser.com OR site:commons.wikimedia.org',
    ],
    "aluminium_electrolytic": [
        '"aluminium electrolytic capacitor" radial 105C product photo site:digikey.com OR site:commons.wikimedia.org',
    ],
    "tantalum_capacitor": [
        '"tantalum capacitor" SMD case product photo site:mouser.com OR site:commons.wikimedia.org',
    ],
    "coil": [
        '"SMD inductor" 0805 OR 1206 shielded product photo site:digikey.com OR site:commons.wikimedia.org',
    ],
    "diode": [
        '"SOD-123" OR "SOD-323" SMD diode package photo site:commons.wikimedia.org OR site:digikey.com',
    ],
    "varistor": [
        '"metal oxide varistor" MOV disc product photo site:commons.wikimedia.org OR site:digikey.com',
    ],
    "shielded": [
        '"shielded inductor" metal can SMD photo site:mouser.com OR site:commons.wikimedia.org',
    ],
    "connector": [
        '"pin header" 2.54mm 2x05 male product photo site:digikey.com OR site:commons.wikimedia.org',
        '"USB-C" receptacle SMD top view photo site:commons.wikimedia.org OR site:mouser.com',
    ],
}

ALLOWED_LICENSES = {"cc0", "pdm", "cc by", "cc by-sa", "cc by 2.0", "cc by 3.0", "cc by 4.0", "cc by-sa 2.0", "cc by-sa 3.0", "cc by-sa 4.0", "public domain", "cc0 1.0"}

FIELDS = ["class_label", "query", "image_url", "local_path", "sha1", "license", "source_page", "status", "notes"]


BROWSER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64; rv:126.0) Gecko/20100101 Firefox/126.0",
]
WIKI_UA = "pcb-crm-research/1.0 (https://github.com/L-Voorhoeve/PCB_element_analysis; noc@wikimedia.org contact required by robot policy)"
MIN_REQUEST_INTERVAL = 1.2
_last_request = [0.0]


def _rate_limit():
    import time
    now = time.time()
    wait = MIN_REQUEST_INTERVAL - (now - _last_request[0])
    if wait > 0:
        time.sleep(wait)
    _last_request[0] = time.time()


def _fetch(url, timeout=25, retries=4, wiki=False):
    import time
    host = urllib.parse.urlparse(url).netloc
    if any(h in host for h in ("wikimedia.org", "wikipedia.org", "openverse.org")):
        wiki = True
    last = None
    for attempt in range(retries):
        try:
            _rate_limit()
            ua = WIKI_UA if wiki else BROWSER_AGENTS[attempt % len(BROWSER_AGENTS)]
            req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "*/*"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            last = e
            if e.code == 429:
                retry_after = e.headers.get("Retry-After")
                time.sleep(float(retry_after) if retry_after else 5.0 * (attempt + 1))
            else:
                time.sleep(1.5 * (attempt + 1))
        except Exception as e:
            last = e
            time.sleep(1.5 * (attempt + 1))
    raise last


def _fetch_image(url):
    return _fetch(url, timeout=10, retries=2)


def query_for_backend(backend, q):
    if backend in ("openverse", "commons"):
        tokens = [t for t in q.split() if not t.lower().startswith("site:") and not t.startswith("-")]
        return " ".join(tokens)
    return q


def search_openverse(query, limit=10, page=1):
    api = (f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(query)}&page_size={limit}"
           f"&page={page}&license=cc0,pdm,by,by-sa")
    data = json.loads(_fetch(api, wiki=True))
    out = []
    for r in data.get("results", []):
        if r.get("url") and r.get("width", 0) >= 300 and r.get("height", 0) >= 300:
            out.append({"url": r["url"], "license": (r.get("license") or "").lower(), "source_page": r.get("foreign_landing_url", "")})
    return out


def search_commons(query, limit=10, page=1):
    api = ("https://commons.wikimedia.org/w/api.php?action=query&format=json&generator=search"
           f"&gsrsearch={urllib.parse.quote(query + ' filetype:bitmap')}&gsrnamespace=6&gsrlimit={limit}"
           f"&gsroffset={(page - 1) * limit}"
           "&prop=imageinfo&iiprop=url|size|extmetadata&iiurlwidth=800")
    data = json.loads(_fetch(api, wiki=True))
    out = []
    for page in (data.get("query", {}).get("pages", {}) or {}).values():
        for ii in page.get("imageinfo", []):
            if ii.get("width", 0) < 300:
                continue
            lic = ((ii.get("extmetadata", {}).get("LicenseShortName", {}) or {}).get("value") or "").lower()
            out.append({"url": ii.get("thumburl") or ii.get("url"), "license": lic, "source_page": ii.get("descriptionurl", "")})
    return out


def _plain(urls, limit, page=1):
    start = (page - 1) * limit
    return [{"url": u, "license": "unknown", "source_page": ""} for u in urls[start:start + limit]]


def search_bing(query, limit=10, page=1):
    html = _fetch("https://www.bing.com/images/search?q=" + urllib.parse.quote(query)).decode("utf-8", "ignore")
    return _plain(re.findall(r'murl&quot;:&quot;(https?://[^&]+)', html), limit, page)


def search_duckduckgo(query, limit=10, page=1):
    html = _fetch("https://duckduckgo.com/?q=" + urllib.parse.quote(query + " images")).decode("utf-8", "ignore")
    m = re.search(r'vqd="([\d-]+)"', html)
    if not m:
        return []
    vqd = m.group(1)
    api = f"https://duckduckgo.com/i.js?l=us-en&o=json&q={urllib.parse.quote(query)}&vqd={vqd}"
    data = json.loads(_fetch(api))
    return _plain([r["image"] for r in data.get("results", []) if r.get("image")], limit, page)


BACKENDS = {
    "openverse": search_openverse,
    "commons": search_commons,
    "bing": search_bing,
    "duckduckgo": search_duckduckgo,
}


def fetch(out_dir, queries=None, limit_per_query=10, backend="auto", allow_unlicensed=False, min_side=300, max_aspect=4.0, page=1):
    os.makedirs(out_dir, exist_ok=True)
    manifest_path = os.path.join(out_dir, "manifest.csv")
    rows = []
    if os.path.exists(manifest_path):
        with open(manifest_path, newline="", encoding="utf-8") as f:
            rows = list(csv.DictReader(f))
    known = {r["sha1"] for r in rows if r.get("sha1")}
    backend_order = [backend] if backend != "auto" else ["openverse", "commons", "bing", "duckduckgo"]
    queries = queries or SEARCH_QUERIES
    for label, qs in queries.items():
        folder = os.path.join(out_dir, label)
        os.makedirs(folder, exist_ok=True)
        for q in qs:
            urls = []
            for b in backend_order:
                try:
                    urls = BACKENDS[b](query_for_backend(b, q), limit_per_query, page)
                    if urls:
                        print(f"[ok] {b}: {len(urls)} results for {q!r}", flush=True)
                        break
                except Exception as e:
                    print(f"[warn] {b} failed for {q!r}: {e}", flush=True)
            if not urls:
                print(f"[warn] all backends failed for {q!r}", flush=True)
                continue
            for item in urls:
                u = item["url"]
                lic = (item.get("license") or "").lower()
                if lic and lic not in ALLOWED_LICENSES:
                    print(f"skip (license {lic!r}): {u[:80]}", flush=True)
                    continue
                if not lic and not allow_unlicensed and "wikimedia" not in u:
                    print(f"skip (unknown license): {u[:80]}", flush=True)
                    continue
                try:
                    blob = _fetch_image(u)
                except Exception as e:
                    print(f"download failed ({type(e).__name__}): {u[:80]}", flush=True)
                    continue
                if len(blob) < 3000:
                    print(f"skip (too small): {u[:80]}", flush=True)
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
                rows.append({"class_label": label, "query": q, "image_url": u, "local_path": path, "sha1": sha,
                             "license": lic or "unknown", "source_page": item.get("source_page", ""),
                             "status": "pending", "notes": ""})
                print(f"saved {label} [{lic or 'unknown'}]: {path}", flush=True)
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
    print(f"{len(pending)} pending images. Keys: y=approve n=reject s=skip q=quit", flush=True)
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
    p.add_argument("--backend", default="auto", choices=["auto", "openverse", "commons", "bing", "duckduckgo"], help="auto = try openverse, commons, bing, duckduckgo in order until one works")
    p.add_argument("--allow-unlicensed", action="store_true", help="also keep images with unknown license from bing/duckduckgo (default: only CC0/PDM/CC-BY/CC-BY-SA from openverse/commons)")
    p.add_argument("--page", type=int, default=1, help="result page per query (increase on re-runs to fetch NEW images; dedup skips repeats)")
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
        rows = fetch(args.out, queries=qs, limit_per_query=args.limit, backend=args.backend, allow_unlicensed=args.allow_unlicensed, page=args.page)
        print(f"manifest: {len(rows)} images", flush=True)
    elif args.command == "approve":
        approve(args.out)
    else:
        export_yolo_labels(args.out)


if __name__ == "__main__":
    main()
