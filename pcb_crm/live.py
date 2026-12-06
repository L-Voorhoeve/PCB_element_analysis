import argparse
import json
import os
from collections import defaultdict
from importlib import resources

from . import composition, pipeline
from .detection import Detection

MODEL_PATH = "best_1280.pt"
CONFIDENCE_THRESHOLD = 0.25
SLICE_HEIGHT = 512
SLICE_WIDTH = 512
OVERLAP_HEIGHT_RATIO = 0.1
OVERLAP_WIDTH_RATIO = 0.1

BASE_COLORS = [
    (0, 0, 255), (0, 255, 0), (255, 0, 0), (0, 255, 255),
    (255, 0, 255), (255, 255, 0), (0, 128, 255),
]


def load_class_map(path=None):
    if path is None:
        with resources.files("pcb_crm.data").joinpath("class_map.json").open(encoding="utf-8") as f:
            return json.load(f)["map"]
    with open(path, encoding="utf-8") as f:
        return json.load(f)["map"]


def map_class_name(class_name, class_map):
    key = str(class_name).strip().lower()
    return class_map.get(key, key)


def predictions_to_detections(predictions, image_name, class_map):
    dets = []
    for p in predictions:
        x1, y1, x2, y2 = p["bbox"]
        dets.append(Detection(
            image=image_name,
            label=map_class_name(p["class_name"], class_map),
            confidence=float(p.get("confidence", 1.0)),
            x=float(x1), y=float(y1),
            w=float(x2) - float(x1), h=float(y2) - float(y1),
        ))
    return dets


def yolo_predict(frame, model, conf):
    results = model.predict(frame, device="cpu", conf=conf, verbose=False)
    preds = []
    boxes = results[0].boxes
    if boxes is not None:
        for box in boxes:
            x1, y1, x2, y2 = map(int, box.xyxy[0].tolist())
            preds.append({
                "class_name": model.names[int(box.cls[0])],
                "bbox": [x1, y1, x2, y2],
                "confidence": float(box.conf[0]) if box.conf is not None else 1.0,
            })
    return preds


def sahi_predict(frame, detection_model, slice_h, slice_w, overlap_h, overlap_w):
    from sahi.predict import get_sliced_prediction
    result = get_sliced_prediction(
        frame,
        detection_model,
        slice_height=slice_h,
        slice_width=slice_w,
        overlap_height_ratio=overlap_h,
        overlap_width_ratio=overlap_w,
    )
    preds = []
    for pred in result.object_prediction_list:
        b = pred.bbox
        preds.append({
            "class_name": pred.category.name,
            "bbox": [int(b.minx), int(b.miny), int(b.maxx), int(b.maxy)],
            "confidence": float(pred.score.value) if pred.score is not None else 1.0,
        })
    return preds


def draw_predictions(image, predictions, class_colors, title):
    import cv2
    annotated = image.copy()
    class_counts = defaultdict(int)
    for pred in predictions:
        class_name = pred["class_name"]
        x1, y1, x2, y2 = pred["bbox"]
        class_counts[class_name] += 1
        color = class_colors.get(class_name, (255, 255, 255))
        cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
    overlay = annotated.copy()
    panel_height = 60 + 30 * len(class_colors)
    cv2.rectangle(overlay, (5, 5), (280, panel_height), (30, 30, 30), -1)
    cv2.addWeighted(overlay, 0.7, annotated, 0.3, 0, annotated)
    cv2.putText(annotated, title, (15, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2, cv2.LINE_AA)
    y = 60
    for class_name, color in class_colors.items():
        count = class_counts.get(class_name, 0)
        cv2.putText(annotated, f"{class_name}: {count}", (15, y), cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2, cv2.LINE_AA)
        y += 30
    cv2.putText(annotated, f"Total: {sum(class_counts.values())}", (15, y + 10), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
    return annotated, class_counts


def materials_lines(results, title="Material estimate"):
    lines = [title, ""]
    for c in results["components"]:
        lines.append(f"{c['label']} [{c['variant']}]: x{c['count']}  {c['total_g']:.4f} g")
    lines.append("")
    lines.append("Elements (mass):")
    for el, e in sorted(results["elements"].items(), key=lambda kv: -kv[1]["mass_g"])[:10]:
        flag = "SRM" if e["srm"] else ("CRM" if e["crm"] else "")
        lines.append(f"  {el}: {e['mass_g']:.4f} g {flag}")
    t = results["totals"]
    lines += ["", f"CRM {t['crm_g']:.4f} g | SRM {t['srm_g']:.4f} g",
              f"value ${t['value_usd']:.2f} | CO2e {t['co2e_kg']:.4f} kg"]
    return lines


def render_materials_panel(results, title="Material estimate", width=460):
    import cv2
    import numpy as np
    lines = materials_lines(results, title)
    panel_h = 30 + 24 * len(lines)
    panel = np.full((panel_h, width, 3), 30, dtype=np.uint8)
    y = 30
    for line in lines:
        cv2.putText(panel, line, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 255, 255), 1, cv2.LINE_AA)
        y += 24
    return panel


def assess_frame(predictions, image_name, comp_map, variants, class_map, normalize=False, mm_per_px=None):
    detections = predictions_to_detections(predictions, image_name, class_map)
    return pipeline.assess(detections, comp_map, variants, normalize=normalize,
                           composition_source="components.xlsx", mm_per_px=mm_per_px)


def run_image(image_path, model_path, components_xlsx, out_dir, conf=CONFIDENCE_THRESHOLD,
              use_sahi=True, slice_h=SLICE_HEIGHT, slice_w=SLICE_WIDTH,
              overlap_h=OVERLAP_HEIGHT_RATIO, overlap_w=OVERLAP_WIDTH_RATIO,
              variants_path=None, show=False, normalize=False, mm_per_px=None):
    import cv2
    frame = cv2.imread(image_path)
    if frame is None:
        raise RuntimeError(f"could not read image: {image_path}")
    model, detection_model, class_colors = _load_models(model_path, conf)
    preds = sahi_predict(frame, detection_model, slice_h, slice_w, overlap_h, overlap_w) if use_sahi else yolo_predict(frame, model, conf)
    comp_data = composition.load_composition(components_xlsx, normalize=normalize)
    variants = pipeline.load_variants(variants_path)
    class_map = load_class_map()
    results = assess_frame(preds, os.path.basename(image_path), comp_data["composition"], variants, class_map, normalize=normalize, mm_per_px=mm_per_px)
    results["composition_rows"] = comp_data.get("rows", [])
    annotated, _ = draw_predictions(frame, preds, class_colors, f"{'SAHI' if use_sahi else 'YOLO'} ({len(preds)} detections)")
    panel = render_materials_panel(results)
    save_outputs(results, annotated, panel, out_dir)
    if show:
        cv2.imshow("Detections", annotated)
        cv2.imshow("Material estimate", panel)
        cv2.waitKey(0)
        cv2.destroyAllWindows()
    return results


def _load_models(model_path, conf):
    from ultralytics import YOLO
    from sahi import AutoDetectionModel
    model = YOLO(model_path)
    detection_model = AutoDetectionModel.from_pretrained(
        model_type="ultralytics",
        model_path=model_path,
        confidence_threshold=conf,
        device="cpu",
    )
    class_colors = {name: BASE_COLORS[i % len(BASE_COLORS)] for i, name in enumerate(model.names.values())}
    return model, detection_model, class_colors


def save_outputs(results, annotated, panel, out_dir):
    import cv2
    os.makedirs(out_dir, exist_ok=True)
    cv2.imwrite(os.path.join(out_dir, "annotated.png"), annotated)
    cv2.imwrite(os.path.join(out_dir, "materials.png"), panel)
    from .report import write_report
    write_report(results, os.path.join(out_dir, "report.html"))
    with open(os.path.join(out_dir, "results.json"), "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2)


def run_live(model_path, camera_index, components_xlsx, out_dir="output/live", conf=CONFIDENCE_THRESHOLD,
             slice_h=SLICE_HEIGHT, slice_w=SLICE_WIDTH,
             overlap_h=OVERLAP_HEIGHT_RATIO, overlap_w=OVERLAP_WIDTH_RATIO,
             variants_path=None, normalize=False, mm_per_px=None):
    import cv2
    import time
    model, detection_model, class_colors = _load_models(model_path, conf)
    comp_data = composition.load_composition(components_xlsx, normalize=normalize)
    variants = pipeline.load_variants(variants_path)
    class_map = load_class_map()

    cap = cv2.VideoCapture(camera_index)
    if not cap.isOpened():
        raise RuntimeError("Could not open camera.")
    print("SPACE = capture image, detect with SAHI and estimate materials")
    print("Q = Quit")
    while True:
        ret, frame = cap.read()
        if not ret:
            break
        cv2.imshow("Camera", frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == 32:
            t0 = time.perf_counter()
            preds = sahi_predict(frame, detection_model, slice_h, slice_w, overlap_h, overlap_w)
            sahi_time = time.perf_counter() - t0
            results = assess_frame(preds, "camera", comp_data["composition"], variants, class_map, normalize=normalize, mm_per_px=mm_per_px)
            results["composition_rows"] = comp_data.get("rows", [])
            annotated, _ = draw_predictions(frame, preds, class_colors, f"SAHI ({sahi_time:.2f}s)")
            panel = render_materials_panel(results)
            save_outputs(results, annotated, panel, out_dir)
            cv2.imshow("Detections", annotated)
            cv2.imshow("Material estimate", panel)
            t = results["totals"]
            print(f"SAHI: {len(preds)} detections | {sahi_time:.3f} s | "
                  f"mass {t['mass_g']:.3f} g | CRM {t['crm_g']:.4f} g | SRM {t['srm_g']:.4f} g | "
                  f"value ${t['value_usd']:.2f} | CO2e {t['co2e_kg']:.4f} kg")
            print("Press any key in a result window to continue...")
            cv2.waitKey(0)
            cv2.destroyWindow("Detections")
            cv2.destroyWindow("Material estimate")
    cap.release()
    cv2.destroyAllWindows()


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pcb-crm-live", description="Live YOLOv26+SAHI detection with material estimation")
    parser.add_argument("--model", default=MODEL_PATH, help="YOLO weights, e.g. best_1280.pt (1280 px input)")
    parser.add_argument("--camera", type=int, default=1)
    parser.add_argument("--image", default=None, help="process a single image instead of the camera")
    parser.add_argument("--components", default=os.path.join(os.path.dirname(__file__), "..", "data", "components.xlsx"))
    parser.add_argument("--out", default="output/live", help="output dir for report.html/results.json/PNGs (each capture in camera mode, or once in image mode)")
    parser.add_argument("--conf", type=float, default=CONFIDENCE_THRESHOLD)
    parser.add_argument("--no-sahi", action="store_true", help="use plain YOLO instead of SAHI sliced prediction")
    parser.add_argument("--show", action="store_true", help="show window in image mode")
    parser.add_argument("--normalize", action="store_true", help="normalize each component composition to 100 wt%%")
    parser.add_argument("--mm-per-px", type=float, default=None, help="pixel scale from a marker/fiducial of known size (mm per pixel); variant matching then uses real package dimensions")
    args = parser.parse_args(argv)
    if args.image:
        run_image(args.image, args.model, args.components, args.out, conf=args.conf,
                  use_sahi=not args.no_sahi, show=args.show, normalize=args.normalize, mm_per_px=args.mm_per_px)
    else:
        run_live(args.model, args.camera, args.components, out_dir=args.out, conf=args.conf, normalize=args.normalize, mm_per_px=args.mm_per_px)


if __name__ == "__main__":
    main()
