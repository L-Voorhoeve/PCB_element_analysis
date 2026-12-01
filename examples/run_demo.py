import os

from pcb_crm.pipeline import run

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

if __name__ == "__main__":
    out = run(
        detections_path=os.path.join(HERE, "detections.json"),
        components_xlsx=os.path.join(ROOT, "data", "components.xlsx"),
        out_dir=os.path.join(ROOT, "output"),
        normalize=False,
    )
    print(out["report_html"])
    print(out["results_json"])
