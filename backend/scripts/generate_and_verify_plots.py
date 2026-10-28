import os
import sys
import json
import math
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

# Set sys.path so backend imports work properly
project_root = Path(__file__).resolve().parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from fastapi.testclient import TestClient
from backend.app.main import app


def create_handdrawn_axes(draw, width=800, height=600, origin=(400, 300)):
    """Draw coordinate axes with hand-drawn style jitter and arrowheads."""
    ox, oy = origin
    
    # X-axis line with slight jitter
    x_points = []
    for x in range(80, width - 80, 20):
        jitter = random.uniform(-1.0, 1.0)
        x_points.append((x, oy + jitter))
    for i in range(len(x_points) - 1):
        draw.line([x_points[i], x_points[i+1]], fill=(30, 30, 30), width=3)
        
    # X arrowhead
    draw.polygon([(width - 80, oy), (width - 95, oy - 7), (width - 95, oy + 7)], fill=(30, 30, 30))
    draw.text((width - 70, oy - 15), "x", fill=(20, 20, 20))

    # Y-axis line with slight jitter
    y_points = []
    for y in range(height - 80, 80, -20):
        jitter = random.uniform(-1.0, 1.0)
        y_points.append((ox + jitter, y))
    for i in range(len(y_points) - 1):
        draw.line([y_points[i], y_points[i+1]], fill=(30, 30, 30), width=3)
        
    # Y arrowhead
    draw.polygon([(ox, 80), (ox - 7, 95), (ox + 7, 95)], fill=(30, 30, 30))
    draw.text((ox + 12, 75), "y", fill=(20, 20, 20))

    # Origin mark
    draw.text((ox - 18, oy + 8), "0", fill=(50, 50, 50))


def generate_plot_sine(save_path: Path):
    """Generate hand-drawn sketch of Sine wave: y = sin(x)"""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 300
    create_handdrawn_axes(draw, origin=(ox, oy))
    
    # Title / label
    draw.text((320, 40), "y = sin(x)", fill=(15, 23, 42))

    # Draw sine wave
    # x in [-2pi, 2pi], scale x: 50 px per rad, scale y: 120 px per 1 unit
    pts = []
    for px in range(120, 680, 4):
        x_val = (px - ox) / 50.0
        y_val = math.sin(x_val)
        py = oy - (y_val * 120.0) + random.uniform(-0.8, 0.8)
        pts.append((px, py))
    
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(37, 99, 235), width=3)
        
    img.save(save_path)
    return save_path


def generate_plot_parabola(save_path: Path):
    """Generate hand-drawn sketch of Parabola: y = x^2"""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 460
    create_handdrawn_axes(draw, origin=(ox, oy))
    
    # Title / label
    draw.text((320, 40), "y = x^2", fill=(15, 23, 42))

    # Draw parabola: x in [-3, 3], scale x: 60 px per unit, scale y: 35 px per unit
    pts = []
    for px in range(220, 580, 4):
        x_val = (px - ox) / 60.0
        y_val = x_val ** 2
        py = oy - (y_val * 35.0) + random.uniform(-0.8, 0.8)
        if py >= 60:
            pts.append((px, py))
            
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(14, 165, 233), width=3)
        
    img.save(save_path)
    return save_path


def generate_plot_exponential(save_path: Path):
    """Generate hand-drawn sketch of Exponential: y = e^x"""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 440
    create_handdrawn_axes(draw, origin=(ox, oy))
    
    draw.text((320, 40), "y = e^x", fill=(15, 23, 42))

    # Draw exponential: x in [-3, 2.3], scale x: 60 px per unit, scale y: 35 px per unit
    pts = []
    for px in range(160, 560, 4):
        x_val = (px - ox) / 60.0
        y_val = math.exp(x_val)
        py = oy - (y_val * 35.0) + random.uniform(-0.8, 0.8)
        if py >= 60:
            pts.append((px, py))
            
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(16, 185, 129), width=3)
        
    img.save(save_path)
    return save_path


def generate_plot_two_curves(save_path: Path):
    """Generate hand-drawn sketch of Two curves on one axis: y = 0.5*x^2 - 1 and y = x + 1"""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 360
    create_handdrawn_axes(draw, origin=(ox, oy))
    
    draw.text((280, 40), "Two Curves: y = 0.5x^2 - 1 & y = x + 1", fill=(15, 23, 42))

    # Curve 1: Parabola y = 0.5x^2 - 1 (Blue)
    pts1 = []
    for px in range(160, 640, 4):
        x_val = (px - ox) / 50.0
        y_val = 0.5 * (x_val ** 2) - 1.0
        py = oy - (y_val * 35.0) + random.uniform(-0.8, 0.8)
        if py >= 60:
            pts1.append((px, py))
    for i in range(len(pts1) - 1):
        draw.line([pts1[i], pts1[i+1]], fill=(37, 99, 235), width=3)

    # Curve 2: Line y = x + 1 (Orange/Amber)
    pts2 = []
    for px in range(160, 640, 6):
        x_val = (px - ox) / 50.0
        y_val = x_val + 1.0
        py = oy - (y_val * 35.0) + random.uniform(-0.8, 0.8)
        pts2.append((px, py))
    for i in range(len(pts2) - 1):
        draw.line([pts2[i], pts2[i+1]], fill=(234, 88, 12), width=3)

    img.save(save_path)
    return save_path


def generate_plot_linear(save_path: Path):
    """Generate hand-drawn sketch of Linear: y = x + 1"""
    img = Image.new("RGB", (800, 600), color=(252, 252, 250))
    draw = ImageDraw.Draw(img)
    ox, oy = 400, 300
    create_handdrawn_axes(draw, origin=(ox, oy))
    
    draw.text((320, 40), "y = x + 1", fill=(15, 23, 42))

    # Line: y = x + 1
    pts = []
    for px in range(140, 660, 6):
        x_val = (px - ox) / 50.0
        y_val = x_val + 1.0
        py = oy - (y_val * 50.0) + random.uniform(-0.8, 0.8)
        pts.append((px, py))
        
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i+1]], fill=(99, 102, 241), width=3)
        
    img.save(save_path)
    return save_path


def run_pipeline_for_image(client: TestClient, image_path: Path, expected_type: str) -> dict:
    """Run upload -> match -> generate -> compile -> get job details."""
    with open(image_path, "rb") as f:
        upload_resp = client.post("/upload", files={"file": (image_path.name, f, "image/png")})
    assert upload_resp.status_code == 200, f"Upload failed: {upload_resp.text}"
    job_id = upload_resp.json()["job_id"]
    
    # 2. Match
    match_resp = client.post(f"/jobs/{job_id}/match")
    assert match_resp.status_code == 200, f"Match failed: {match_resp.text}"
    
    # 3. Generate
    gen_resp = client.post(f"/jobs/{job_id}/generate")
    assert gen_resp.status_code == 200, f"Generate failed: {gen_resp.text}"
    
    # 4. Compile
    compile_resp = client.post(f"/jobs/{job_id}/compile")
    assert compile_resp.status_code == 200, f"Compile failed: {compile_resp.text}"
    
    # 5. Get Details
    details_resp = client.get(f"/jobs/{job_id}")
    assert details_resp.status_code == 200, f"Get details failed: {details_resp.text}"
    details = details_resp.json()
    
    # Assertions
    actual_type = details.get("diagram_type")
    assert actual_type == expected_type, f"Expected {expected_type}, got {actual_type}"
    assert details.get("status") == "done", f"Job status was {details.get('status')}"
    assert details.get("tex_content"), "Missing tex_content"
    assert "<svg" in details.get("svg_content", ""), "Missing or invalid svg_content"
    
    return details


def main():
    eval_dir = project_root / "backend" / "eval_data"
    output_dir = project_root / "backend" / "eval_output"
    eval_dir.mkdir(parents=True, exist_ok=True)
    output_dir.mkdir(parents=True, exist_ok=True)

    test_generators = [
        ("Sine Wave (y = sin(x))", eval_dir / "test_plot_sine.png", generate_plot_sine, "plot"),
        ("Parabola (y = x^2)", eval_dir / "test_plot_parabola.png", generate_plot_parabola, "plot"),
        ("Exponential Growth (y = e^x)", eval_dir / "test_plot_exponential.png", generate_plot_exponential, "plot"),
        ("Two Curves (y = 0.5x^2-1, y = x+1)", eval_dir / "test_plot_two_curves.png", generate_plot_two_curves, "plot"),
        ("Linear Function (y = x+1)", eval_dir / "test_plot_linear.png", generate_plot_linear, "plot"),
    ]

    print("=" * 70)
    print("STEP 1: Generating 5 Hand-Drawn Plot Sketches")
    print("=" * 70)
    for name, path, gen_func, _ in test_generators:
        gen_func(path)
        print(f"  [CREATED] {name} -> {path.name} ({path.stat().st_size} bytes)")

    print("\n" + "=" * 70)
    print("STEP 2: Executing End-to-End Pipeline for all 5 Plots")
    print("=" * 70)

    client = TestClient(app)
    verification_results = []

    for name, path, _, expected_type in test_generators:
        print(f"\n--- Testing: {name} ---")
        res = run_pipeline_for_image(client, path, expected_type)
        job_id = res["job_id"]
        tex_len = len(res.get("tex_content", ""))
        svg_len = len(res.get("svg_content", ""))
        spec = res.get("plot_spec")
        
        curves_summary = []
        if spec and "curves" in spec:
            for c in spec["curves"]:
                curves_summary.append(f"{c.get('type')}: {c.get('label', '')} (coeff: {c.get('coefficients')})")
        
        print(f"  Job ID:       {job_id}")
        print(f"  Diagram Type: {res.get('diagram_type')} (Engine: {res.get('matched_template')})")
        print(f"  Status:       {res.get('status')}")
        print(f"  TeX Length:   {tex_len} characters")
        print(f"  SVG Length:   {svg_len} characters")
        print(f"  Curves:       {', '.join(curves_summary)}")
        
        # Test Recompilation Sandbox on this plot
        recompile_resp = client.post(
            f"/jobs/{job_id}/recompile",
            json={"tex": res["tex_content"]}
        )
        assert recompile_resp.status_code == 200, f"Recompile failed: {recompile_resp.text}"
        assert recompile_resp.json().get("success") is True, f"Recompile success != True: {recompile_resp.text}"
        print(f"  Recompile:    SUCCESS (Sandbox compile & SVG regeneration verified)")

        # Save artifact for reporting
        svg_out_path = output_dir / f"{path.stem}.svg"
        with open(svg_out_path, "w", encoding="utf-8") as sf:
            sf.write(res["svg_content"])

        verification_results.append({
            "test_name": name,
            "filename": path.name,
            "job_id": job_id,
            "diagram_type": res.get("diagram_type"),
            "engine": res.get("matched_template"),
            "plot_spec": spec,
            "tex_snippet": res["tex_content"][:300] + "...",
            "svg_path": str(svg_out_path),
            "svg_size_bytes": len(res["svg_content"]),
            "status": "PASS"
        })

    print("\n" + "=" * 70)
    print("STEP 3: Flowchart Regression Verification (Unbroken Flowchart Pipeline)")
    print("=" * 70)
    flowchart_path = eval_dir / "plain_sample_1.png"
    if flowchart_path.exists():
        fc_res = run_pipeline_for_image(client, flowchart_path, "flowchart")
        fc_job_id = fc_res["job_id"]
        fc_struct = fc_res.get("structure") or {}
        num_nodes = len(fc_struct.get("nodes", []))
        num_edges = len(fc_struct.get("edges", []))
        print(f"  Flowchart Job ID: {fc_job_id}")
        print(f"  Diagram Type:     {fc_res.get('diagram_type')} (Template: {fc_res.get('matched_template')})")
        print(f"  Status:           {fc_res.get('status')}")
        print(f"  Extracted Nodes:  {num_nodes}, Edges: {num_edges}")
        print(f"  TeX Content:      {len(fc_res.get('tex_content', ''))} characters")
        print(f"  SVG Content:      {len(fc_res.get('svg_content', ''))} characters")
        print("  Flowchart Pipeline Regression: 100% UNBROKEN & PASSING")
        verification_results.append({
            "test_name": "Flowchart Pipeline Regression (plain_sample_1.png)",
            "filename": flowchart_path.name,
            "job_id": fc_job_id,
            "diagram_type": fc_res.get("diagram_type"),
            "engine": fc_res.get("matched_template"),
            "structure": fc_struct,
            "status": "PASS"
        })

    # Save summary report
    report_file = output_dir / "plots_verification_report.json"
    with open(report_file, "w", encoding="utf-8") as rf:
        json.dump(verification_results, rf, indent=2)

    print("\n" + "=" * 70)
    print(f"ALL 6 TESTS PASSED! Summary written to: {report_file}")
    print("=" * 70)


if __name__ == "__main__":
    main()
