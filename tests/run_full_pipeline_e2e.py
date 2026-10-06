import os
import sys
import json
import time
from pathlib import Path

# Add project root to sys.path
project_root = Path(__file__).resolve().parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from fastapi.testclient import TestClient
from backend.app.main import app

def main():
    client = TestClient(app)
    samples_dir = project_root / "tests" / "samples"
    storage_dir = project_root / "backend" / "storage"
    
    sample_files = sorted(list(samples_dir.glob("*.png")))
    if not sample_files:
        print("No sample files found in tests/samples/. Generating test samples first...")
        from tests.generate_and_test_samples import main as gen_main
        gen_main()
        sample_files = sorted(list(samples_dir.glob("*.png")))
        
    print("=" * 90)
    print(f"RUNNING COMPLETE SKETCH2TIKZ PIPELINE END-TO-END ON ALL {len(sample_files)} SAMPLES")
    print("=" * 90)
    print("Pipeline Chain: Upload -> Preprocess & Derule -> Structure Extract -> Template Match -> Plan & Generate TikZ -> Compile & Self-Correct\n")

    summary = {
        "first_try_successes": [],
        "retry_successes": [],
        "manual_review_failures": []
    }

    report_table = []

    for idx, sample_path in enumerate(sample_files, 1):
        filename = sample_path.name
        t0 = time.time()
        
        # 1. Phase 1 & 2: Upload, Preprocess, Derule & Extract Structure
        with open(sample_path, "rb") as f:
            upload_resp = client.post(
                "/upload?deruling=true&extract=true",
                files={"file": (filename, f, "image/png")}
            )
        assert upload_resp.status_code == 200, f"Upload failed for {filename}: {upload_resp.text}"
        upload_data = upload_resp.json()
        job_id = upload_data["job_id"]
        job_dir = storage_dir / job_id
        
        # 2. Phase 3: Template Matching
        match_resp = client.get(f"/jobs/{job_id}/match")
        assert match_resp.status_code == 200, f"Template match failed for {job_id}: {match_resp.text}"
        match_data = match_resp.json()
        matched_tpl = match_data["matched_template"]
        match_score = match_data["similarity_score"]
        
        # 3. Phase 4: TikZ Generation
        gen_resp = client.get(f"/jobs/{job_id}/generate")
        assert gen_resp.status_code == 200, f"TikZ generation failed for {job_id}: {gen_resp.text}"
        gen_data = gen_resp.json()
        op_count = len(gen_data["operations"].get("operations", []))
        
        # 4. Phase 5 & 6: Compilation & Automated Self-Correction Loop
        compile_resp = client.post(f"/jobs/{job_id}/compile")
        assert compile_resp.status_code == 200, f"Compile endpoint failed for {job_id}: {compile_resp.text}"
        compile_data = compile_resp.json()
        
        status = compile_data.get("status")
        attempts = compile_data.get("compile_attempts", 1)
        elapsed = time.time() - t0
        
        item_info = {
            "index": idx,
            "filename": filename,
            "job_id": job_id,
            "matched_template": matched_tpl,
            "similarity_score": match_score,
            "operations_applied": op_count,
            "compile_status": status,
            "compile_attempts": attempts,
            "elapsed_seconds": round(elapsed, 2),
            "pdf_generated": (job_dir / "output.pdf").exists(),
            "tex_generated": (job_dir / "generated.tex").exists(),
            "error_log": compile_data.get("error_log")
        }
        report_table.append(item_info)
        
        if status == "compiled" and attempts == 1:
            summary["first_try_successes"].append(item_info)
            res_str = "SUCCESS (First Try)"
        elif status == "compiled" and attempts > 1:
            summary["retry_successes"].append(item_info)
            res_str = f"SUCCESS (Self-Corrected on attempt {attempts})"
        else:
            summary["manual_review_failures"].append(item_info)
            res_str = "NEEDS MANUAL REVIEW"
            
        print(f"[{idx:2d}/10] {filename:20s} | Job: {job_id[:8]}.. | Tpl: {matched_tpl} ({match_score:.3f}) | Status: {res_str} | Time: {elapsed:.2f}s")

    print("\n" + "=" * 90)
    print("END-TO-END PIPELINE SUMMARY RESULTS")
    print("=" * 90)
    print(f"Total Processed       : {len(sample_files)}")
    print(f"First-Try Successes   : {len(summary['first_try_successes'])} / {len(sample_files)}")
    print(f"Retry Successes       : {len(summary['retry_successes'])} / {len(sample_files)}")
    print(f"Manual Review Failures: {len(summary['manual_review_failures'])} / {len(sample_files)}")
    print("=" * 90)
    
    # Save complete report to disk
    with open(project_root / "tests" / "e2e_pipeline_report.json", "w", encoding="utf-8") as rf:
        json.dump({
            "total": len(sample_files),
            "first_try_success_count": len(summary["first_try_successes"]),
            "retry_success_count": len(summary["retry_successes"]),
            "manual_review_count": len(summary["manual_review_failures"]),
            "details": report_table
        }, rf, indent=2)

if __name__ == "__main__":
    main()
