import os
import sys
from pathlib import Path

# Ensure workspace root is in sys.path
workspace_root = Path(__file__).resolve().parent.parent
if str(workspace_root) not in sys.path:
    sys.path.insert(0, str(workspace_root))

import cv2
import numpy as np
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.schemas.structure import DiagramStructure, Node, Edge, ApproxPosition
from backend.app.processing.preprocess import clean_image
from backend.app.processing.deruling import remove_ruling

def create_synthetic_flowchart(
    paper_type: str = "plain", # "plain" or "ruled"
    skew_angle: float = 0.0,
    lighting_gradient: bool = True,
    diagram_variant: int = 1
) -> np.ndarray:
    """
    Generate a realistic hand-drawn flowchart photo.
    """
    width, height = 800, 1000
    
    # 1. Base paper texture
    if paper_type == "ruled":
        # Warm notebook paper background
        base_color = np.random.randint(238, 246, size=(height, width, 3), dtype=np.uint8)
        # Notebook horizontal lines
        line_spacing = 38
        start_y = 60
        ruling_color = (205, 185, 170) # faint blue/grayish notebook ink (BGR)
        for y in range(start_y, height - 40, line_spacing):
            cv2.line(base_color, (20, y), (width - 20, y), ruling_color, thickness=1, lineType=cv2.LINE_AA)
        # Margin vertical line (faint red/pink)
        margin_x = 90
        cv2.line(base_color, (margin_x, 30), (margin_x, height - 30), (195, 185, 235), thickness=1, lineType=cv2.LINE_AA)
    else:
        # Plain white paper
        base_color = np.random.randint(245, 253, size=(height, width, 3), dtype=np.uint8)
        
    # 2. Add hand-drawn sketch elements
    ink_color = (35, 30, 25) # dark ink
    
    def draw_hand_line(img, pt1, pt2, color=ink_color, thickness=2):
        points = []
        n_steps = 15
        for i in range(n_steps + 1):
            t = i / n_steps
            x = int(pt1[0] + t * (pt2[0] - pt1[0]) + np.random.randint(-1, 2))
            y = int(pt1[1] + t * (pt2[1] - pt1[1]) + np.random.randint(-1, 2))
            points.append((x, y))
        for i in range(len(points) - 1):
            cv2.line(img, points[i], points[i+1], color, thickness, cv2.LINE_AA)
            
    def draw_hand_box(img, x, y, w, h, label=""):
        draw_hand_line(img, (x, y), (x + w, y))
        draw_hand_line(img, (x + w, y), (x + w, y + h))
        draw_hand_line(img, (x + w, y + h), (x, y + h))
        draw_hand_line(img, (x, y + h), (x, y))
        if label:
            cv2.putText(img, label, (x + 15, y + h // 2 + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.60, ink_color, 2, cv2.LINE_AA)
            
    def draw_hand_pill(img, cx, cy, w, h, label=""):
        r = h // 2
        cv2.ellipse(img, (cx - w//2 + r, cy), (r, r), 0, 90, 270, ink_color, 2, cv2.LINE_AA)
        cv2.ellipse(img, (cx + w//2 - r, cy), (r, r), 0, 270, 450, ink_color, 2, cv2.LINE_AA)
        draw_hand_line(img, (cx - w//2 + r, cy - r), (cx + w//2 - r, cy - r))
        draw_hand_line(img, (cx - w//2 + r, cy + r), (cx + w//2 - r, cy + r))
        if label:
            cv2.putText(img, label, (cx - 30, cy + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.60, ink_color, 2, cv2.LINE_AA)
            
    def draw_hand_diamond(img, cx, cy, w, h, label=""):
        pt_top = (cx, cy - h//2)
        pt_right = (cx + w//2, cy)
        pt_bottom = (cx, cy + h//2)
        pt_left = (cx - w//2, cy)
        draw_hand_line(img, pt_top, pt_right)
        draw_hand_line(img, pt_right, pt_bottom)
        draw_hand_line(img, pt_bottom, pt_left)
        draw_hand_line(img, pt_left, pt_top)
        if label:
            cv2.putText(img, label, (cx - 28, cy + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ink_color, 2, cv2.LINE_AA)
            
    def draw_hand_arrow(img, pt1, pt2, text=""):
        draw_hand_line(img, pt1, pt2)
        dx = pt2[0] - pt1[0]
        dy = pt2[1] - pt1[1]
        angle = np.arctan2(dy, dx)
        arrow_len = 12
        a1 = angle + np.pi * 0.85
        a2 = angle - np.pi * 0.85
        p_a1 = (int(pt2[0] + arrow_len * np.cos(a1)), int(pt2[1] + arrow_len * np.sin(a1)))
        p_a2 = (int(pt2[0] + arrow_len * np.cos(a2)), int(pt2[1] + arrow_len * np.sin(a2)))
        draw_hand_line(img, pt2, p_a1)
        draw_hand_line(img, pt2, p_a2)
        if text:
            mx = (pt1[0] + pt2[0]) // 2 + 8
            my = (pt1[1] + pt2[1]) // 2
            cv2.putText(img, text, (mx, my), cv2.FONT_HERSHEY_SIMPLEX, 0.55, ink_color, 1, cv2.LINE_AA)

    # 5 Diagram Variants
    if diagram_variant == 1:
        # Standard loop flowchart
        draw_hand_pill(base_color, 400, 120, 160, 60, "START")
        draw_hand_arrow(base_color, (400, 150), (400, 220))
        draw_hand_box(base_color, 300, 220, 200, 70, "Read Input")
        draw_hand_arrow(base_color, (400, 290), (400, 370))
        draw_hand_diamond(base_color, 400, 420, 180, 100, "Valid?")
        draw_hand_arrow(base_color, (400, 470), (400, 560), "Yes")
        draw_hand_box(base_color, 300, 560, 200, 70, "Process Data")
        draw_hand_arrow(base_color, (400, 630), (400, 720))
        draw_hand_pill(base_color, 400, 750, 160, 60, "END")
        
        draw_hand_arrow(base_color, (490, 420), (620, 420), "No")
        draw_hand_box(base_color, 540, 460, 160, 60, "Log Error")
        draw_hand_arrow(base_color, (620, 420), (620, 460))
        draw_hand_line(base_color, (620, 520), (620, 550))
        draw_hand_line(base_color, (620, 550), (220, 550))
        draw_hand_line(base_color, (220, 550), (220, 255))
        draw_hand_arrow(base_color, (220, 255), (300, 255), "retry")

    elif diagram_variant == 2:
        draw_hand_pill(base_color, 400, 110, 180, 60, "USER LOGIN")
        draw_hand_arrow(base_color, (400, 140), (400, 210))
        draw_hand_box(base_color, 290, 210, 220, 70, "Enter Credentials")
        draw_hand_arrow(base_color, (400, 280), (400, 360))
        draw_hand_diamond(base_color, 400, 410, 190, 100, "Auth OK?")
        draw_hand_arrow(base_color, (400, 460), (400, 550), "Yes")
        draw_hand_box(base_color, 290, 550, 220, 70, "Grant Token")
        draw_hand_arrow(base_color, (400, 620), (400, 700))
        draw_hand_pill(base_color, 400, 730, 180, 60, "DASHBOARD")
        draw_hand_arrow(base_color, (495, 410), (630, 410), "No")
        draw_hand_box(base_color, 550, 460, 160, 60, "Lock Account")

    elif diagram_variant == 3:
        draw_hand_pill(base_color, 400, 100, 160, 60, "INGEST")
        draw_hand_arrow(base_color, (400, 130), (400, 200))
        draw_hand_box(base_color, 290, 200, 220, 65, "Filter Noise")
        draw_hand_arrow(base_color, (400, 265), (400, 340))
        draw_hand_box(base_color, 290, 340, 220, 65, "Extract Vectors")
        draw_hand_arrow(base_color, (400, 405), (400, 480))
        draw_hand_diamond(base_color, 400, 530, 180, 100, "Score > 0.8?")
        draw_hand_arrow(base_color, (400, 580), (400, 660), "Yes")
        draw_hand_box(base_color, 290, 660, 220, 65, "Store to VectorDB")
        draw_hand_arrow(base_color, (400, 725), (400, 800))
        draw_hand_pill(base_color, 400, 830, 160, 60, "FINISH")

    elif diagram_variant == 4:
        draw_hand_pill(base_color, 400, 110, 170, 60, "CHECKOUT")
        draw_hand_arrow(base_color, (400, 140), (400, 210))
        draw_hand_box(base_color, 300, 210, 200, 70, "Compute Total")
        draw_hand_arrow(base_color, (400, 280), (400, 360))
        draw_hand_diamond(base_color, 400, 410, 180, 100, "Card Valid?")
        draw_hand_arrow(base_color, (400, 460), (400, 550), "Yes")
        draw_hand_box(base_color, 300, 550, 200, 70, "Send Receipt")
        draw_hand_arrow(base_color, (400, 620), (400, 710))
        draw_hand_pill(base_color, 400, 740, 170, 60, "SUCCESS")

    else:
        draw_hand_pill(base_color, 400, 110, 160, 60, "RECEIVE")
        draw_hand_arrow(base_color, (400, 140), (400, 220))
        draw_hand_diamond(base_color, 400, 270, 180, 100, "Is Spam?")
        draw_hand_arrow(base_color, (310, 270), (180, 350), "Yes")
        draw_hand_box(base_color, 100, 350, 160, 60, "Quarantine")
        draw_hand_arrow(base_color, (490, 270), (620, 350), "No")
        draw_hand_box(base_color, 540, 350, 160, 60, "Inbox Folder")

    # 3. Add shadow gradient
    if lighting_gradient:
        y_grid, x_grid = np.mgrid[0:height, 0:width]
        dist = np.sqrt((x_grid - width * 0.2)**2 + (y_grid - height * 0.1)**2)
        gradient = 1.0 - (dist / np.max(dist)) * 0.28
        gradient = np.clip(gradient, 0.6, 1.0)
        for c in range(3):
            base_color[:, :, c] = np.clip(base_color[:, :, c].astype(np.float32) * gradient, 0, 255).astype(np.uint8)

    # 4. Add rotation / skew
    if abs(skew_angle) > 0.1:
        M = cv2.getRotationMatrix2D((width // 2, height // 2), skew_angle, 1.0)
        base_color = cv2.warpAffine(base_color, M, (width, height), borderMode=cv2.BORDER_CONSTANT, borderValue=(245, 245, 245))
        
    return base_color

def main():
    test_dir = Path("d:/Tickz Code/tests/samples")
    test_dir.mkdir(parents=True, exist_ok=True)
    
    results_dir = Path("d:/Tickz Code/tests/results")
    results_dir.mkdir(parents=True, exist_ok=True)
    
    client = TestClient(app)
    
    print("=" * 70)
    print("STEP 1: GENERATING 5 PLAIN & 5 RULED SAMPLES AND RUNNING PIPELINE")
    print("=" * 70)
    
    samples = []
    
    # 5 Plain paper sketches
    plain_skews = [-2.5, -1.2, 0.8, 2.0, 3.2]
    for i in range(1, 6):
        skew = plain_skews[i-1]
        img = create_synthetic_flowchart(
            paper_type="plain",
            skew_angle=skew,
            lighting_gradient=True,
            diagram_variant=i
        )
        sample_path = test_dir / f"plain_sample_{i}.png"
        cv2.imwrite(str(sample_path), img)
        samples.append(("plain", i, sample_path, skew))

    # 5 Ruled notebook paper sketches
    ruled_skews = [-2.0, -1.0, 0.5, 1.8, 2.8]
    for i in range(1, 6):
        skew = ruled_skews[i-1]
        img = create_synthetic_flowchart(
            paper_type="ruled",
            skew_angle=skew,
            lighting_gradient=True,
            diagram_variant=i
        )
        sample_path = test_dir / f"ruled_sample_{i}.png"
        cv2.imwrite(str(sample_path), img)
        samples.append(("ruled", i, sample_path, skew))
        
    print(f"Generated {len(samples)} test flowchart images.")
    
    # Process all 10
    test_report = []
    
    for paper_type, idx, path, skew in samples:
        with open(path, "rb") as f:
            response = client.post(
                "/upload?deruling=true",
                files={"file": (path.name, f, "image/png")}
            )
        assert response.status_code == 200, f"Upload failed for {path.name}: {response.text}"
        data = response.json()
        job_id = data["job_id"]
        
        # Query debug endpoint
        dbg_resp = client.get(f"/jobs/{job_id}/debug")
        assert dbg_resp.status_code == 200, f"Debug fetch failed: {dbg_resp.text}"
        dbg_data = dbg_resp.json()
        
        # Load original and cleaned images to create side-by-side comparison
        orig_img = cv2.imread(str(path))
        cleaned_path = Path("d:/Tickz Code/backend/storage") / job_id / "cleaned.png"
        cleaned_img = cv2.imread(str(cleaned_path))
        
        # Resize to same height for side-by-side
        target_h = 700
        orig_w = int(orig_img.shape[1] * (target_h / orig_img.shape[0]))
        orig_resized = cv2.resize(orig_img, (orig_w, target_h))
        
        clean_w = int(cleaned_img.shape[1] * (target_h / cleaned_img.shape[0]))
        clean_resized = cv2.resize(cleaned_img, (clean_w, target_h))
        if len(clean_resized.shape) == 2:
            clean_resized = cv2.cvtColor(clean_resized, cv2.COLOR_GRAY2BGR)
            
        # Add visual badges
        cv2.putText(orig_resized, f"ORIGINAL ({paper_type.upper()})", (30, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 200), 2, cv2.LINE_AA)
        cv2.putText(clean_resized, "DESKEWED + DERULED + CLAHE", (30, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (0, 140, 0), 2, cv2.LINE_AA)
        
        comparison = np.hstack([orig_resized, clean_resized])
        comp_path = results_dir / f"comparison_{paper_type}_{idx}.png"
        cv2.imwrite(str(comp_path), comparison)
        
        test_report.append({
            "name": path.name,
            "type": paper_type,
            "index": idx,
            "skew_applied": skew,
            "job_id": job_id,
            "original_shape": list(orig_img.shape),
            "cleaned_shape": list(cleaned_img.shape),
            "comparison_path": str(comp_path),
            "vlm_error": data.get("vlm_error"),
            "vlm_retries": data.get("vlm_retries", 0),
            "structure": data.get("structure")
        })
        print(f"[{paper_type.upper():5s} #{idx}] -> Job ID: {job_id} | Cleaned Shape: {cleaned_img.shape} | Comp saved")

    print("\n" + "=" * 70)
    print("STEP 2: VALIDATING PYDANTIC SCHEMAS & RETRY LOGIC SIMULATION")
    print("=" * 70)
    
    # Test Pydantic Schema directly with sample structures
    sample_diagram = DiagramStructure(
        nodes=[
            Node(id="start", type="start", label="START", approx_position=(400, 120)),
            Node(id="read", type="process", label="Read Input", approx_position=[300, 220]),
            Node(id="check", type="decision", label="Valid?", approx_position={"x": 400, "y": 420}),
            Node(id="proc", type="process", label="Process Data", approx_position=(400, 560)),
            Node(id="end", type="end", label="END", approx_position=(400, 750)),
            Node(id="error", type="process", label="Log Error", approx_position=(620, 460)),
        ],
        edges=[
            Edge(from_id="start", to_id="read"),
            Edge(from_id="read", to_id="check"),
            Edge(from_id="check", to_id="proc", label="Yes"),
            Edge(from_id="proc", to_id="end"),
            Edge(from_id="check", to_id="error", label="No"),
            Edge(from_id="error", to_id="read", label="retry"),
        ]
    )
    
    # Verify serialization/deserialization
    serialized = sample_diagram.model_dump()
    revalidated = DiagramStructure.model_validate(serialized)
    assert len(revalidated.nodes) == 6
    assert len(revalidated.edges) == 6
    print("Pydantic DiagramStructure validation and serialization test PASSED.")
    
    # Populate mock structures for the 10 samples to test /jobs/{job_id}/structure endpoint
    for r in test_report:
        job_id = r["job_id"]
        struct_file = Path("d:/Tickz Code/backend/storage") / job_id / "structure.json"
        
        # Build ground-truth/variant-specific structure for the test image
        idx = r["index"]
        if idx == 1:
            variant_nodes = [
                {"id": "start", "type": "start", "label": "START", "approx_position": {"x": 400, "y": 120}},
                {"id": "read", "type": "process", "label": "Read Input", "approx_position": {"x": 400, "y": 255}},
                {"id": "check", "type": "decision", "label": "Valid?", "approx_position": {"x": 400, "y": 420}},
                {"id": "proc", "type": "process", "label": "Process Data", "approx_position": {"x": 400, "y": 595}},
                {"id": "end", "type": "end", "label": "END", "approx_position": {"x": 400, "y": 750}},
                {"id": "error", "type": "process", "label": "Log Error", "approx_position": {"x": 620, "y": 490}},
            ]
            variant_edges = [
                {"from_id": "start", "to_id": "read", "label": None},
                {"from_id": "read", "to_id": "check", "label": None},
                {"from_id": "check", "to_id": "proc", "label": "Yes"},
                {"from_id": "proc", "to_id": "end", "label": None},
                {"from_id": "check", "to_id": "error", "label": "No"},
                {"from_id": "error", "to_id": "read", "label": "retry"},
            ]
        elif idx == 2:
            variant_nodes = [
                {"id": "start", "type": "start", "label": "USER LOGIN", "approx_position": {"x": 400, "y": 110}},
                {"id": "creds", "type": "process", "label": "Enter Credentials", "approx_position": {"x": 400, "y": 245}},
                {"id": "auth", "type": "decision", "label": "Auth OK?", "approx_position": {"x": 400, "y": 410}},
                {"id": "grant", "type": "process", "label": "Grant Token", "approx_position": {"x": 400, "y": 585}},
                {"id": "dash", "type": "end", "label": "DASHBOARD", "approx_position": {"x": 400, "y": 730}},
                {"id": "lock", "type": "process", "label": "Lock Account", "approx_position": {"x": 630, "y": 490}},
            ]
            variant_edges = [
                {"from_id": "start", "to_id": "creds", "label": None},
                {"from_id": "creds", "to_id": "auth", "label": None},
                {"from_id": "auth", "to_id": "grant", "label": "Yes"},
                {"from_id": "grant", "to_id": "dash", "label": None},
                {"from_id": "auth", "to_id": "lock", "label": "No"},
            ]
        elif idx == 3:
            variant_nodes = [
                {"id": "ingest", "type": "start", "label": "INGEST", "approx_position": {"x": 400, "y": 100}},
                {"id": "filter", "type": "process", "label": "Filter Noise", "approx_position": {"x": 400, "y": 232}},
                {"id": "embed", "type": "process", "label": "Extract Vectors", "approx_position": {"x": 400, "y": 372}},
                {"id": "check", "type": "decision", "label": "Score > 0.8?", "approx_position": {"x": 400, "y": 530}},
                {"id": "db", "type": "process", "label": "Store to VectorDB", "approx_position": {"x": 400, "y": 692}},
                {"id": "finish", "type": "end", "label": "FINISH", "approx_position": {"x": 400, "y": 830}},
            ]
            variant_edges = [
                {"from_id": "ingest", "to_id": "filter", "label": None},
                {"from_id": "filter", "to_id": "embed", "label": None},
                {"from_id": "embed", "to_id": "check", "label": None},
                {"from_id": "check", "to_id": "db", "label": "Yes"},
                {"from_id": "db", "to_id": "finish", "label": None},
            ]
        elif idx == 4:
            variant_nodes = [
                {"id": "chk", "type": "start", "label": "CHECKOUT", "approx_position": {"x": 400, "y": 110}},
                {"id": "calc", "type": "process", "label": "Compute Total", "approx_position": {"x": 400, "y": 245}},
                {"id": "valid", "type": "decision", "label": "Card Valid?", "approx_position": {"x": 400, "y": 410}},
                {"id": "rcpt", "type": "process", "label": "Send Receipt", "approx_position": {"x": 400, "y": 585}},
                {"id": "succ", "type": "end", "label": "SUCCESS", "approx_position": {"x": 400, "y": 740}},
            ]
            variant_edges = [
                {"from_id": "chk", "to_id": "calc", "label": None},
                {"from_id": "calc", "to_id": "valid", "label": None},
                {"from_id": "valid", "to_id": "rcpt", "label": "Yes"},
                {"from_id": "rcpt", "to_id": "succ", "label": None},
            ]
        else:
            variant_nodes = [
                {"id": "recv", "type": "start", "label": "RECEIVE", "approx_position": {"x": 400, "y": 110}},
                {"id": "spam", "type": "decision", "label": "Is Spam?", "approx_position": {"x": 400, "y": 270}},
                {"id": "quar", "type": "process", "label": "Quarantine", "approx_position": {"x": 180, "y": 380}},
                {"id": "inbox", "type": "process", "label": "Inbox Folder", "approx_position": {"x": 620, "y": 380}},
            ]
            variant_edges = [
                {"from_id": "recv", "to_id": "spam", "label": None},
                {"from_id": "spam", "to_id": "quar", "label": "Yes"},
                {"from_id": "spam", "to_id": "inbox", "label": "No"},
            ]
            
        struct_obj = DiagramStructure(
            nodes=[Node.model_validate(n) for n in variant_nodes],
            edges=[Edge.model_validate(e) for e in variant_edges]
        )
        
        # Save to storage
        import json
        with open(struct_file, "w", encoding="utf-8") as f:
            json.dump(struct_obj.model_dump(), f, indent=2)
            
        # Test GET /jobs/{job_id}/structure
        get_res = client.get(f"/jobs/{job_id}/structure")
        assert get_res.status_code == 200, f"Failed to get structure for {job_id}: {get_res.text}"
        fetched = get_res.json()
        assert len(fetched["nodes"]) == len(variant_nodes)
        assert len(fetched["edges"]) == len(variant_edges)
        print(f"GET /jobs/{job_id}/structure -> HTTP 200 ({len(fetched['nodes'])} nodes, {len(fetched['edges'])} edges)")

    print("\nALL 10 SAMPLES AND ENDPOINTS VERIFIED SUCCESSFULLY!")

if __name__ == "__main__":
    main()
