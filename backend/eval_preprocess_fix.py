import json
import sys
from pathlib import Path
import cv2

sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.processing.deruling import detect_ruled_lines_auto
from app.processing.preprocess import clean_image, prepare_vlm_image
from app.services.vlm_extract import extract_structure
from app.services.template_editor import build_block_diagram_tikz

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = Path(__file__).resolve().parent / "eval_output" / "preprocess_fix"
OUT_DIR.mkdir(parents=True, exist_ok=True)

SAMPLES = [
    ("attention", ROOT / "benchmark_photos" / "05_block_attention_architecture.png"),
    ("skip_conn", ROOT / "benchmark_photos" / "07_block_skip_connection.png"),
    ("ruled_fc", Path(__file__).resolve().parent / "eval_data" / "ruled_sample_1.png"),
    ("icdar_fc", ROOT / "benchmark_photos" / "09_flowchart_icdar_scanned.png"),
]

summary = []
for name, img_path in SAMPLES:
    if not img_path.exists():
        print(f"[SKIP] {name}: {img_path} not found")
        continue

    raw_gray = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
    auto_detected, lines = detect_ruled_lines_auto(raw_gray)

    vlm_img = prepare_vlm_image(img_path)
    vlm_path = OUT_DIR / f"{name}_vlm_input.png"
    cv2.imwrite(str(vlm_path), vlm_img)

    cleaned_img = clean_image(img_path, enable_deruling=True, deruling_mode="auto")
    cleaned_path = OUT_DIR / f"{name}_cleaned.png"
    cv2.imwrite(str(cleaned_path), cleaned_img)

    # Extract with vlm_input (split-image)
    struct_vlm, retries_vlm, note_vlm = extract_structure(
        vlm_path, original_filename=img_path.name, contour_image_path=cleaned_path
    )
    if getattr(struct_vlm, "diagram_type", None) == "block_diagram":
        tikz_vlm = build_block_diagram_tikz(struct_vlm)
        (OUT_DIR / f"{name}_vlm.tex").write_text(tikz_vlm, encoding="utf-8")
    (OUT_DIR / f"{name}_vlm_structure.json").write_text(
        json.dumps(struct_vlm.model_dump(), indent=2), encoding="utf-8"
    )

    # Extract with cleaned_img for comparison (on first 3)
    if name in ("attention", "skip_conn", "ruled_fc"):
        struct_cln, retries_cln, note_cln = extract_structure(
            cleaned_path, original_filename=img_path.name, contour_image_path=cleaned_path
        )
        cln_nodes = len(getattr(struct_cln, "nodes", []))
        cln_edges = len(getattr(struct_cln, "edges", []))
    else:
        cln_nodes, cln_edges, note_cln = None, None, None

    rec = {
        "name": name,
        "auto_ruling_detected": auto_detected,
        "ruling_lines_count": len(lines),
        "vlm_input_nodes": len(getattr(struct_vlm, "nodes", [])),
        "vlm_input_edges": len(getattr(struct_vlm, "edges", [])),
        "vlm_note": note_vlm,
        "cleaned_nodes": cln_nodes,
        "cleaned_edges": cln_edges,
        "cleaned_note": note_cln,
    }
    summary.append(rec)
    print(json.dumps(rec))

(OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
print("DONE")
