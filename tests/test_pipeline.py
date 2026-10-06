import os
import sys
from pathlib import Path
import pytest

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


@pytest.fixture
def client():
    return TestClient(app)


def test_health_check(client):
    res = client.get("/health")
    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_pydantic_structure_schema():
    node1 = Node(id="start", type="start", label="START", approx_position=(100, 200))
    node2 = Node(id="proc1", type="process", label="Process Step", approx_position=[300, 400])
    node3 = Node(id="dec1", type="decision", label="Valid?", approx_position={"x": 500, "y": 600})
    
    edge1 = Edge(from_id="start", to_id="proc1")
    edge2 = Edge(from_id="proc1", to_id="dec1", label="Yes")
    
    diagram = DiagramStructure(nodes=[node1, node2, node3], edges=[edge1, edge2])
    dump = diagram.model_dump()
    
    assert len(dump["nodes"]) == 3
    assert len(dump["edges"]) == 2
    assert dump["nodes"][0]["type"] == "start"
    assert dump["edges"][1]["label"] == "Yes"


def test_upload_and_debug_endpoints(client, tmp_path):
    # Create test image
    test_img = np.full((600, 800, 3), 245, dtype=np.uint8)
    cv2.rectangle(test_img, (200, 200), (600, 400), (30, 30, 30), 2)
    cv2.putText(test_img, "Test Process", (250, 310), cv2.FONT_HERSHEY_SIMPLEX, 1, (30, 30, 30), 2)
    
    img_path = tmp_path / "test_flowchart.png"
    cv2.imwrite(str(img_path), test_img)
    
    with open(img_path, "rb") as f:
        res = client.post(
            "/upload?deruling=true",
            files={"file": ("test_flowchart.png", f, "image/png")}
        )
    assert res.status_code == 200
    data = res.json()
    assert "job_id" in data
    job_id = data["job_id"]
    
    # Test debug JSON endpoint
    debug_res = client.get(f"/jobs/{job_id}/debug")
    assert debug_res.status_code == 200
    dbg_data = debug_res.json()
    assert dbg_data["job_id"] == job_id
    assert "original_base64" in dbg_data
    assert "cleaned_base64" in dbg_data
    
    # Test debug HTML view
    view_res = client.get(f"/jobs/{job_id}/debug/view")
    assert view_res.status_code == 200
    assert "text/html" in view_res.headers["content-type"]


def test_template_matching_flow(client):
    # Retrieve existing job with structure
    from backend.app.config import settings
    jobs = [p for p in settings.storage_dir.iterdir() if p.is_dir() and (p / "structure.json").exists()]
    if jobs:
        test_job = jobs[0].name
        res = client.get(f"/jobs/{test_job}/match")
        assert res.status_code == 200
        data = res.json()
        assert "matched_template" in data
        assert "similarity_score" in data
        assert data["matched_template"] == "flowchart"
        assert data["similarity_score"] > 0.6
        assert (settings.storage_dir / test_job / "match.json").exists()


def test_generate_tikz_flow(client):
    from backend.app.config import settings
    jobs = [p for p in settings.storage_dir.iterdir() if p.is_dir() and (p / "structure.json").exists()]
    if jobs:
        test_job = jobs[0].name
        res = client.get(f"/jobs/{test_job}/generate")
        assert res.status_code == 200
        data = res.json()
        assert "tex" in data
        assert "\\documentclass" in data["tex"]
        assert "\\begin{tikzpicture}" in data["tex"]
        assert (settings.storage_dir / test_job / "generated.tex").exists()


def test_compile_flow(client):
    from backend.app.config import settings
    jobs = [p for p in settings.storage_dir.iterdir() if p.is_dir() and (p / "generated.tex").exists()]
    if jobs:
        test_job = jobs[0].name
        res = client.post(f"/jobs/{test_job}/compile")
        assert res.status_code == 200
        data = res.json()
        assert data["status"] == "compiled"
        assert (settings.storage_dir / test_job / "output.pdf").exists()


def test_compile_self_correction(client, tmp_path):
    from backend.app.config import settings
    from backend.app.services.compile_tex import compile_and_self_correct
    
    jobs = [p for p in settings.storage_dir.iterdir() if p.is_dir() and (p / "generated.tex").exists()]
    if jobs:
        test_job = jobs[0].name
        tex_path = settings.storage_dir / test_job / "generated.tex"
        
        # Inject intentional syntax error to test self-correction
        with open(tex_path, "r", encoding="utf-8") as f:
            valid_tex = f.read()
            
        corrupt_tex = valid_tex.replace("\\begin{document}", "\\begin{document}\n\\undefcommand")
        with open(tex_path, "w", encoding="utf-8") as f:
            f.write(corrupt_tex)
            
        # Run compile with self-correction
        result = compile_and_self_correct(test_job, max_attempts=3)
        assert result["status"] == "compiled"
        assert (settings.storage_dir / test_job / "output.pdf").exists()


def test_render_svg_and_jobs_endpoint(client):
    from backend.app.config import settings
    from backend.app.services.render_svg import pdf_to_svg
    
    jobs = [p for p in settings.storage_dir.iterdir() if p.is_dir() and (p / "generated.tex").exists()]
    if jobs:
        test_job = jobs[0].name
        
        # Test render_svg
        svg_path = pdf_to_svg(test_job)
        assert svg_path.exists()
        assert (settings.storage_dir / test_job / "output.svg").exists()
        
        # Test GET /jobs/{job_id}
        res = client.get(f"/jobs/{test_job}")
        assert res.status_code == 200
        data = res.json()
        assert data["job_id"] == test_job
        assert data["status"] in ["done", "compiled"]
        assert data["tex_url"] is not None
        assert data["pdf_url"] is not None
        assert data["svg_url"] is not None
        assert len(data["tex_content"]) > 0
        assert "<svg" in data["svg_content"]
        
        # Test GET /jobs listing
        list_res = client.get("/jobs")
        assert list_res.status_code == 200
        assert isinstance(list_res.json(), list)
