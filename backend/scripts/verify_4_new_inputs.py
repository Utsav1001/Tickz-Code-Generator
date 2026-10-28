import os
import sys
import json
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from fastapi.testclient import TestClient
from backend.app.main import app


def draw_grid_and_axes(draw, width=800, height=600, origin=(360, 310), x_span=(-18, 26), y_span=(-14, 14)):
    """Draw a mathematical coordinate grid with tick marks and numbers."""
    ox, oy = origin
    x_min, x_max = x_span
    y_min, y_max = y_span
    
    scale_x = (width - 140) / (x_max - x_min)
    scale_y = (height - 120) / (y_max - y_min)

    # Grid lines (light gray)
    for x_val in range(int(x_min), int(x_max) + 1, 2):
        px = ox + (x_val * scale_x)
        draw.line([(px, 40), (px, height - 40)], fill=(230, 235, 240), width=1)
    for y_val in range(int(y_min), int(y_max) + 1, 2):
        py = oy - (y_val * scale_y)
        draw.line([(60, py), (width - 60, py)], fill=(230, 235, 240), width=1)

    # X Axis line (darker with hand-drawn jitter)
    draw.line([(60, oy), (width - 50, oy)], fill=(30, 41, 59), width=2)
    # X arrow
    draw.polygon([(width - 50, oy), (width - 62, oy - 5), (width - 62, oy + 5)], fill=(30, 41, 59))
    draw.text((width - 42, oy - 8), "x", fill=(15, 23, 42))

    # Y Axis line
    draw.line([(ox, height - 40), (ox, 45)], fill=(30, 41, 59), width=2)
    # Y arrow
    draw.polygon([(ox, 45), (ox - 5, 57), (ox + 5, 57)], fill=(30, 41, 59))
    draw.text((ox + 8, 45), "y", fill=(15, 23, 42))

    # Ticks & labels
    for x_val in range(-15, 26, 5):
        if x_val == 0:
            continue
        px = ox + (x_val * scale_x)
        draw.line([(px, oy - 3), (px, oy + 3)], fill=(51, 65, 85), width=1)
        draw.text((px - 8, oy + 6), str(x_val), fill=(71, 85, 105))

    for y_val in range(-10, 15, 5):
        if y_val == 0:
            continue
        py = oy - (y_val * scale_y)
        draw.line([(ox - 3, py), (ox + 3, py)], fill=(51, 65, 85), width=1)
        draw.text((ox - 22, py - 6), str(y_val), fill=(71, 85, 105))

    return scale_x, scale_y


def generate_no_equation_sketch(save_path: Path):
    """1. A plot with NO equation text - ambiguous wavy curve on axes."""
    img = Image.new("RGB", (800, 600), color=(253, 253, 252))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 300

    # Axes with jitter
    draw.line([(80, oy), (720, oy)], fill=(30, 30, 30), width=2)
    draw.polygon([(720, oy), (708, oy - 5), (708, oy + 5)], fill=(30, 30, 30))
    draw.text((728, oy - 10), "x", fill=(20, 20, 20))

    draw.line([(ox, 520), (ox, 80)], fill=(30, 30, 30), width=2)
    draw.polygon([(ox, 80), (ox - 5, 92), (ox + 5, 92)], fill=(30, 30, 30))
    draw.text((ox + 8, 75), "y", fill=(20, 20, 20))

    # Ambiguous random scribble / irregular wavy stroke with NO equation
    pts = []
    for px in range(150, 650, 6):
        t = (px - ox) / 70.0
        # Irregular polynomial-like squiggle without formula
        py = oy - (35 * math.sin(t * 1.7) + 20 * math.cos(t * 3.1) - 15 * math.sin(t * 0.4)) + random.uniform(-1.0, 1.0)
        pts.append((px, py))
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(30, 64, 175), width=3)

    img.save(save_path)
    return save_path


def generate_handdrawn_parabola_sketch(save_path: Path):
    """2. A truly hand-drawn parabola: f(x) = 0.5x^2 - 3x - 8 with marked vertex and intercepts."""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 330, 300
    scale_x, scale_y = draw_grid_and_axes(draw, 800, 600, (ox, oy), (-18, 26), (-14, 14))

    # Title / Equation
    draw.text((ox - 40, 70), "f(x) = 0.5x^2 - 3x - 8", fill=(15, 23, 42))

    # Parabola: f(x) = 0.5*x^2 - 3*x - 8
    pts = []
    for x_val_10 in range(-60, 120, 2):
        x_val = x_val_10 / 10.0
        y_val = 0.5 * (x_val ** 2) - 3.0 * x_val - 8.0
        px = ox + (x_val * scale_x)
        py = oy - (y_val * scale_y) + random.uniform(-0.6, 0.6)
        if 50 <= py <= 550 and 60 <= px <= 740:
            pts.append((px, py))
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(30, 64, 175), width=3)

    # Annotated Marked Points
    marked = [
        (3.0, -12.5, "vertex = (3, -12.5)", (10, 8)),
        (-2.0, 0.0, "(-2, 0)", (-45, 10)),
        (8.0, 0.0, "(8, 0)", (8, 10)),
        (0.0, -8.0, "(0, -8)", (-45, -5)),
        (-3.0, 5.5, "(-3, 5.5)", (-55, -12)),
        (5.0, -10.5, "(5, -10.5)", (8, 8)),
        (10.0, 12.0, "(10, 12)", (8, -12)),
    ]
    for mx, my, mlbl, (dx, dy) in marked:
        px = ox + (mx * scale_x)
        py = oy - (my * scale_y)
        draw.ellipse([(px - 4, py - 4), (px + 4, py + 4)], fill=(15, 23, 42))
        draw.text((px + dx, py + dy), mlbl, fill=(15, 23, 42))

    img.save(save_path)
    return save_path


def generate_sine_wave_sketch(save_path: Path):
    """3. Sine wave: y = sin(x) with marked peaks and roots."""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 300
    scale_x, scale_y = draw_grid_and_axes(draw, 800, 600, (ox, oy), (-7, 7), (-2, 2))

    draw.text((ox - 40, 55), "y = sin(x)", fill=(15, 23, 42))

    pts = []
    for px in range(120, 680, 4):
        xv = (px - ox) / scale_x
        yv = math.sin(xv)
        py = oy - (yv * scale_y) + random.uniform(-0.6, 0.6)
        pts.append((px, py))
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(37, 99, 235), width=3)

    # Marked points: (pi/2, 1), (-pi/2, -1), (0, 0)
    marked = [
        (1.57, 1.0, "(pi/2, 1)", (5, -16)),
        (-1.57, -1.0, "(-pi/2, -1)", (-65, 8)),
        (0.0, 0.0, "(0, 0)", (6, 6)),
    ]
    for mx, my, mlbl, (dx, dy) in marked:
        px = ox + (mx * scale_x)
        py = oy - (my * scale_y)
        draw.ellipse([(px - 4, py - 4), (px + 4, py + 4)], fill=(15, 23, 42))
        draw.text((px + dx, py + dy), mlbl, fill=(15, 23, 42))

    img.save(save_path)
    return save_path


def generate_two_curves_sketch(save_path: Path):
    """4. Two curves on one axis: y = 0.5x^2 - 1 and y = x + 1 with intersection."""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 360
    scale_x, scale_y = draw_grid_and_axes(draw, 800, 600, (ox, oy), (-5, 5), (-3, 11))

    draw.text((ox - 90, 50), "y = 0.5x^2 - 1  and  y = x + 1", fill=(15, 23, 42))

    # Curve 1: Parabola
    pts1 = []
    for px in range(180, 620, 4):
        xv = (px - ox) / scale_x
        yv = 0.5 * (xv ** 2) - 1.0
        py = oy - (yv * scale_y) + random.uniform(-0.5, 0.5)
        if 60 <= py <= 540:
            pts1.append((px, py))
    for i in range(len(pts1) - 1):
        draw.line([pts1[i], pts1[i+1]], fill=(37, 99, 235), width=3)

    # Curve 2: Line y = x + 1
    pts2 = []
    for px in range(180, 620, 6):
        xv = (px - ox) / scale_x
        yv = xv + 1.0
        py = oy - (yv * scale_y) + random.uniform(-0.5, 0.5)
        pts2.append((px, py))
    for i in range(len(pts2) - 1):
        draw.line([pts2[i], pts2[i+1]], fill=(234, 88, 12), width=3)

    # Marked intersection
    marked = [
        (-1.0, 0.0, "(-1, 0)", (-45, -12)),
        (3.0, 4.0, "intersection (3, 4)", (8, -12)),
    ]
    for mx, my, mlbl, (dx, dy) in marked:
        px = ox + (mx * scale_x)
        py = oy - (my * scale_y)
        draw.ellipse([(px - 4, py - 4), (px + 4, py + 4)], fill=(15, 23, 42))
        draw.text((px + dx, py + dy), mlbl, fill=(15, 23, 42))

    img.save(save_path)
    return save_path


def main():
    eval_dir = project_root / "backend" / "eval_data"
    output_dir = project_root / "backend" / "eval_output"
    eval_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    test_cases = [
        ("Plot with No Equation Text", eval_dir / "test_plot_no_equation.png", generate_no_equation_sketch, True),
        ("Truly Hand-Drawn Parabola", eval_dir / "test_plot_handdrawn_parabola.png", generate_handdrawn_parabola_sketch, False),
        ("Sine Wave Function", eval_dir / "test_plot_sine_wave.png", generate_sine_wave_sketch, False),
        ("Two Curves on One Axis", eval_dir / "test_plot_two_curves.png", generate_two_curves_sketch, False),
    ]

    print("=" * 70)
    print("STEP 1: Synthesizing the 4 New Technical Sketch Inputs")
    print("=" * 70)
    for name, path, gen_func, should_fail in test_cases:
        gen_func(path)
        print(f"  [SYNTHESIZED] {name} -> {path.name} ({path.stat().st_size} bytes)")

    print("\n" + "=" * 70)
    print("STEP 2: Executing Pipeline & Verifying Fail-Loud / Precision Semantics")
    print("=" * 70)

    client = TestClient(app)
    results = []

    for name, path, _, should_fail in test_cases:
        print(f"\n>>> Running Pipeline for: {name}")
        with open(path, "rb") as f:
            upload_resp = client.post("/upload", files={"file": (path.name, f, "image/png")})
        
        assert upload_resp.status_code == 200, f"Upload request failed: {upload_resp.text}"
        upload_data = upload_resp.json()
        job_id = upload_data["job_id"]
        structure_extracted = upload_data.get("structure_extracted", False)

        if should_fail:
            # Case 1: Must fail loudly without fabricating a curve
            print(f"  Upload response structure_extracted: {structure_extracted}")
            if not structure_extracted:
                print(f"  [CONFIRMED FAIL-LOUD] VLM extraction safely halted as required!")
                print(f"  VLM Diagnostic Message: {upload_data.get('vlm_error')}")
                results.append({
                    "test_name": name,
                    "filename": path.name,
                    "job_id": job_id,
                    "diagram_type": "plot",
                    "structure_json": None,
                    "rendered_svg": None,
                    "fail_loud_status": "PASS - Safely rejected without hallucinating curves"
                })
                continue
            else:
                # If extraction did not fail, check if curves is empty
                struct_res = client.get(f"/jobs/{job_id}").json()
                assert len(struct_res.get("plot_spec", {}).get("curves", [])) == 0, "Failed loud rule violated: curves were fabricated!"

        # Cases 2, 3, 4: Successful extraction and compilation
        assert structure_extracted, f"Extraction unexpectedly failed for {name}: {upload_data.get('vlm_error')}"
        
        # Match
        match_resp = client.post(f"/jobs/{job_id}/match")
        assert match_resp.status_code == 200, f"Match failed: {match_resp.text}"

        # Generate
        gen_resp = client.post(f"/jobs/{job_id}/generate")
        assert gen_resp.status_code == 200, f"Generate failed: {gen_resp.text}"

        # Compile
        comp_resp = client.post(f"/jobs/{job_id}/compile")
        assert comp_resp.status_code == 200, f"Compile failed: {comp_resp.text}"

        # Get Full Details
        job_details = client.get(f"/jobs/{job_id}").json()
        assert job_details.get("status") == "done", f"Status != done: {job_details.get('status')}"
        assert job_details.get("diagram_type") == "plot"
        assert "<svg" in job_details.get("svg_content", "")
        
        spec = job_details.get("plot_spec")
        marked_pts = spec.get("marked_points", [])
        
        print(f"  Job ID:           {job_id}")
        print(f"  Diagram Type:     {job_details.get('diagram_type')}")
        print(f"  Engine:           {job_details.get('matched_template')}")
        print(f"  Title:            {spec.get('title')}")
        print(f"  X Range:          {spec.get('x_range')}")
        print(f"  Y Range:          {spec.get('y_range')}")
        print(f"  Curves Count:     {len(spec.get('curves', []))}")
        print(f"  Marked Points:    {len(marked_pts)} annotated coordinates")
        for pt in marked_pts:
            print(f"    - ({pt.get('x')}, {pt.get('y')}): {pt.get('label')}")

        # Save structure.json and rendered SVG in output_dir
        out_struct_path = output_dir / f"{path.stem}_structure.json"
        with open(out_struct_path, "w", encoding="utf-8") as sf:
            json.dump(spec, sf, indent=2)

        out_svg_path = output_dir / f"{path.stem}_rendered.svg"
        with open(out_svg_path, "w", encoding="utf-8") as sf:
            sf.write(job_details["svg_content"])

        out_tex_path = output_dir / f"{path.stem}_generated.tex"
        with open(out_tex_path, "w", encoding="utf-8") as tf:
            tf.write(job_details["tex_content"])

        print(f"  Saved structure:  {out_struct_path.name}")
        print(f"  Saved SVG render: {out_svg_path.name} ({len(job_details['svg_content'])} bytes)")

        # Verify Recompile sandbox with marked points & exponents
        recomp_res = client.post(f"/jobs/{job_id}/recompile", json={"tex": job_details["tex_content"]})
        assert recomp_res.status_code == 200 and recomp_res.json().get("success") is True, f"Recompile failed: {recomp_res.text}"
        print(f"  Recompile Check:  PASS")

        results.append({
            "test_name": name,
            "filename": path.name,
            "job_id": job_id,
            "diagram_type": "plot",
            "structure_json": spec,
            "structure_path": str(out_struct_path),
            "rendered_svg_path": str(out_svg_path),
            "svg_size_bytes": len(job_details["svg_content"]),
            "fail_loud_status": "N/A - Valid function plot",
            "status": "PASS"
        })

    report_path = output_dir / "review_4_inputs_verification.json"
    with open(report_path, "w", encoding="utf-8") as rf:
        json.dump(results, rf, indent=2)

    print("\n" + "=" * 70)
    print(f"ALL 4 INPUT VERIFICATIONS COMPLETED SUCCESSFULLY!")
    print(f"Report written to: {report_path}")
    print("=" * 70)


if __name__ == "__main__":
    main()
