import argparse

from .pipeline import run


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pcb-crm", description="PCB critical raw materials pipeline: YOLO detections -> masses -> composition -> CRM/SRM, value, CO2e -> HTML report")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("run", help="run the full pipeline")
    p.add_argument("--detections", required=True, help="JSON file with YOLO detections (list of {image,label,confidence,bbox:[x,y,w,h]})")
    p.add_argument("--components", required=True, help="components.xlsx with literature/experimental sheets")
    p.add_argument("--out", required=True, help="output directory for results.json and report.html")
    p.add_argument("--normalize", action="store_true", help="normalize each component composition to 100 wt%")
    p.add_argument("--variants", default=None, help="optional custom component size-variant table (JSON)")
    p.add_argument("--mm-per-px", type=float, default=None, help="pixel scale from a marker/fiducial of known size (mm per pixel); variant matching then uses real package dimensions (w_mm/h_mm)")
    args = parser.parse_args(argv)
    out = run(args.detections, args.components, args.out, normalize=args.normalize, variants_path=args.variants, mm_per_px=args.mm_per_px)
    print(f"results: {out['results_json']}")
    print(f"report:  {out['report_html']}")
    t = out["results"]["totals"]
    print(f"mass={t['mass_g']:.4f} g  CRM={t['crm_g']:.6f} g  SRM={t['srm_g']:.6f} g  value=${t['value_usd']:.2f}  CO2e={t['co2e_kg']:.4f} kg")


if __name__ == "__main__":
    main()
