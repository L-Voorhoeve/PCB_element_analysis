import argparse
import json
import os

from .live import load_class_map, map_class_name


def load_box_annotations(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    boxes = []
    if isinstance(data, dict) and "annotations" in data:
        for a in data["annotations"]:
            b = a["bbox"]
            boxes.append({"image": a.get("image", ""), "class_name": a.get("class_name", a.get("category", "")), "bbox": [float(b[0]), float(b[1]), float(b[2]), float(b[3])]})
    elif isinstance(data, list):
        for a in data:
            b = a["bbox"]
            boxes.append({"image": a.get("image", ""), "class_name": a.get("label", a.get("class_name", "")), "bbox": [float(b[0]), float(b[1]), float(b[2]), float(b[3])]})
    else:
        raise ValueError("unsupported annotation format: expected list or {'annotations': [...]}")
    return boxes


def load_yolo_boxes(label_dir, class_names):
    boxes = []
    for fn in sorted(os.listdir(label_dir)):
        if not fn.endswith(".txt"):
            continue
        image = os.path.splitext(fn)[0] + ".jpg"
        with open(os.path.join(label_dir, fn), encoding="utf-8") as f:
            for line in f:
                parts = line.split()
                if len(parts) < 5:
                    continue
                cls = class_names[int(parts[0])]
                x, y, w, h = map(float, parts[1:5])
                boxes.append({"image": image, "class_name": cls, "bbox": [x, y, x + w, y + h]})
    return boxes


def build_predictor(model_cfg, checkpoint, model_type="sam2", device="cpu"):
    if model_type == "sam2":
        from sam2.build_sam import build_sam2
        from sam2.sam2_image_predictor import SAM2ImagePredictor
        model = build_sam2(model_cfg, checkpoint, device=device)
        return SAM2ImagePredictor(model)
    from segment_anything import SamPredictor, sam_model_registry
    sam = sam_model_registry[model_cfg](checkpoint=checkpoint)
    sam.to(device)
    return SamPredictor(sam)


def segment_boxes(predictor, image, boxes, model_type="sam2"):
    import numpy as np
    predictor.set_image(image)
    results = []
    for b in boxes:
        x1, y1, x2, y2 = b["bbox"]
        box = np.array([[x1, y1, x2, y2]], dtype=np.float32)
        if model_type == "sam2":
            masks, scores, _ = predictor.predict(box=box, multimask_output=False)
        else:
            masks, scores, _ = predictor.predict(box=box, multimask_output=False)
        m = masks[int(np.argmax(scores))]
        results.append({"class_name": b["class_name"], "bbox": b["bbox"], "mask": m, "score": float(np.max(scores))})
    return results


def mask_to_polygon(mask):
    import numpy as np
    try:
        import cv2
        contours, _ = cv2.findContours(mask.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return []
        c = max(contours, key=cv2.contourArea)
        return c.reshape(-1, 2).tolist()
    except ImportError:
        ys, xs = np.nonzero(mask)
        if len(xs) == 0:
            return []
        return [[int(xs.min()), int(ys.min())], [int(xs.max()), int(ys.min())], [int(xs.max()), int(ys.max())], [int(xs.min()), int(ys.max())]]


def masks_to_yolo_seg(segments, image_w, image_h, class_names, class_map):
    lines = []
    for s in segments:
        label = map_class_name(s["class_name"], class_map)
        cls_id = class_names.index(label) if label in class_names else class_names.index(s["class_name"]) if s["class_name"] in class_names else -1
        poly = mask_to_polygon(s["mask"])
        if not poly:
            continue
        pts = " ".join(f"{x / image_w:.6f} {y / image_h:.6f}" for x, y in poly)
        lines.append(f"{cls_id} {pts}")
    return lines


def export_outputs(segments, image_name, out_dir, image_w, image_h, class_names, class_map):
    import numpy as np
    os.makedirs(os.path.join(out_dir, "labels"), exist_ok=True)
    os.makedirs(os.path.join(out_dir, "masks"), exist_ok=True)
    label_lines = masks_to_yolo_seg(segments, image_w, image_h, class_names, class_map)
    stem = os.path.splitext(image_name)[0]
    with open(os.path.join(out_dir, "labels", stem + ".txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(label_lines))
    semantic = np.zeros((image_h, image_w), dtype=np.uint8)
    for s in segments:
        label = map_class_name(s["class_name"], class_map)
        cid = class_names.index(label) + 1 if label in class_names else 0
        semantic[s["mask"]] = cid
    try:
        import cv2
        cv2.imwrite(os.path.join(out_dir, "masks", stem + ".png"), semantic)
    except ImportError:
        np.save(os.path.join(out_dir, "masks", stem + ".npy"), semantic)
    return label_lines


def run(images_dir, boxes_path, out_dir, model_cfg=None, checkpoint=None, model_type="sam2", class_map_path=None, device="cpu"):
    import numpy as np
    try:
        import cv2
        read = lambda p: cv2.imread(p)
    except ImportError:
        from PIL import Image
        read = lambda p: np.array(Image.open(p).convert("RGB"))
    class_map = load_class_map(class_map_path)
    boxes = load_box_annotations(boxes_path)
    class_names = sorted(set(map_class_name(b["class_name"], class_map) for b in boxes))
    predictor = build_predictor(model_cfg, checkpoint, model_type, device) if checkpoint else None
    summary = []
    for fn in sorted(os.listdir(images_dir)):
        if not fn.lower().endswith((".jpg", ".jpeg", ".png")):
            continue
        image = read(os.path.join(images_dir, fn))
        h, w = image.shape[:2]
        img_boxes = [b for b in boxes if b["image"] in ("", fn)]
        if predictor is None or not img_boxes:
            summary.append({"image": fn, "segments": 0})
            continue
        segments = segment_boxes(predictor, image, img_boxes, model_type)
        lines = export_outputs(segments, fn, out_dir, w, h, class_names, class_map)
        summary.append({"image": fn, "segments": len(lines)})
    with open(os.path.join(out_dir, "classes.txt"), "w", encoding="utf-8") as f:
        f.write("\n".join(class_names))
    with open(os.path.join(out_dir, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(prog="pcb-crm-segment", description="Convert hand-drawn bounding boxes to semantic segmentation masks via box-prompted SAM/SAM2")
    parser.add_argument("--images", required=True, help="folder with PCB images")
    parser.add_argument("--boxes", required=True, help="JSON annotations: [{image, class_name, bbox:[x1,y1,x2,y2]}]")
    parser.add_argument("--out", required=True, help="output dir (labels/, masks/, classes.txt, summary.json)")
    parser.add_argument("--checkpoint", default=None, help="SAM/SAM2 checkpoint path")
    parser.add_argument("--model-cfg", default=None, help="SAM2 model config (sam2) or model type (sam)")
    parser.add_argument("--model-type", default="sam2", choices=["sam2", "sam"])
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args(argv)
    summary = run(args.images, args.boxes, args.out, model_cfg=args.model_cfg, checkpoint=args.checkpoint, model_type=args.model_type, device=args.device)
    for s in summary:
        print(f"{s['image']}: {s['segments']} segments")


if __name__ == "__main__":
    main()
