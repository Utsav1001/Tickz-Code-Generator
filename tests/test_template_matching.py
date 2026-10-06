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
    print(f"RUNNING TEMPLATE MATCHING ON {len(jobs)} TEST SAMPLES")
    print("=" * 80)
    
    results = []
    
    for job_dir in sorted(jobs, key=lambda p: p.name):
        job_id = job_dir.name
        meta_path = job_dir / "metadata.json"
        filename = job_id
        if meta_path.exists():
            with open(meta_path, "r", encoding="utf-8") as mf:
                meta = json.load(mf)
                filename = meta.get("filename", job_id)
                
        # Call GET /jobs/{job_id}/match
        res = client.get(f"/jobs/{job_id}/match")
        assert res.status_code == 200, f"Match request failed for {job_id}: {res.text}"
        data = res.json()
        
        # Verify match.json was written to disk
        match_file = job_dir / "match.json"
        assert match_file.exists(), f"match.json not saved in {job_dir}"
        
        top_template = data["matched_template"]
        display_name = data.get("display_name", top_template)
        score = data["similarity_score"]
        candidates = data.get("candidate_matches", [])
        
        candidate_summary = ", ".join([f"{c['template_name']} ({c['score']:.3f})" for c in candidates[:3]])
        
        results.append({
            "job_id": job_id,
            "filename": filename,
            "matched_template": top_template,
            "display_name": display_name,
            "score": score,
            "candidates": candidate_summary
        })
        
        print(f"[{filename:18s}] -> Matched: {top_template:14s} | Score: {score:.4f} | Top 3: {candidate_summary}")

    print("\n" + "=" * 80)
    print(f"ALL {len(results)} SAMPLES MATCHED SUCCESSFULLY AND SAVED TO DISK!")
    print("=" * 80)

if __name__ == "__main__":
    main()
