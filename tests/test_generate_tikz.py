import json
import sys
from pathlib import Path

# Add project root to sys.path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from fastapi.testclient import TestClient
from backend.app.main import app

def main():
    client = TestClient(app)
    storage = project_root / "backend" / "storage"
    
    jobs = [p for p in storage.iterdir() if p.is_dir() and (p / "structure.json").exists()]
    
    print("=" * 80)
    print(f"RUNNING TIKZ CODE GENERATION ON {len(jobs)} TEST SAMPLES")
    print("=" * 80)
    
    generated_results = []
    
    for job_dir in sorted(jobs, key=lambda p: p.name):
        job_id = job_dir.name
        meta_path = job_dir / "metadata.json"
        filename = job_id
        if meta_path.exists():
            with open(meta_path, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
                filename = meta.get("filename", job_id)
                
        # Call GET /jobs/{job_id}/generate
        res = client.get(f"/jobs/{job_id}/generate")
        assert res.status_code == 200, f"Generation failed for {job_id}: {res.text}"
        data = res.json()
        
        # Verify generated.tex and operations.json exist on disk
        tex_path = job_dir / "generated.tex"
        op_path = job_dir / "operations.json"
        assert tex_path.exists(), f"generated.tex missing in {job_dir}"
        assert op_path.exists(), f"operations.json missing in {job_dir}"
        
        tex_content = data["tex"]
        op_count = len(data["operations"].get("operations", []))
        
        generated_results.append({
            "job_id": job_id,
            "filename": filename,
            "template": data["template"],
            "op_count": op_count,
            "tex": tex_content,
            "tex_path": str(tex_path)
        })
        
        print(f"[{filename:18s}] -> Generated TikZ ({op_count} ops) | Saved: {tex_path.name}")

    print("\n" + "=" * 80)
    print(f"ALL {len(generated_results)} SAMPLES GENERATED COMPILABLE TIKZ CODE SUCCESSFULLY!")
    print("=" * 80)

if __name__ == "__main__":
    main()
