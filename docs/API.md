# API Reference

Base URL (local development): `http://127.0.0.1:8000` (proxied by Vite at `/upload` and `/jobs` during `npm run dev`).

## Endpoints

| Method | Path | Purpose | Request | Response Summary |
| :--- | :--- | :--- | :--- | :--- |
| `GET` | `/health` | Health check | — | `{"status": "ok"}` |
| `POST` | `/upload` | Upload image, preprocess, optionally extract structure | `multipart/form-data` (`file`), query: `deruling` (bool), `deruling_mode` (`auto\|on\|off`), `extract` (bool), `job_id` (optional) | `job_id`, `status`, `structure_extracted`, `structure` or `extraction_error`, `stages` |
| `GET` | `/jobs/{job_id}/structure` | Get extracted `DiagramStructure` or `PlotSpec` | Path: `job_id` | JSON structure (`nodes`, `edges` or `curves`) |
| `POST` / `GET` | `/jobs/{job_id}/match` | Match structure against OpenTikZ templates | Path: `job_id` | `matched_template`, `similarity_score`, `template_description` |
| `POST` / `GET` | `/jobs/{job_id}/generate` | Synthesize standalone TikZ/LaTeX (`generated.tex`) | Path: `job_id` | `job_id`, `status`, `tex_content`, `svg_content` |
| `POST` / `GET` | `/jobs/{job_id}/compile` | Compile `generated.tex` to `output.pdf` (up to 3 retries) | Path: `job_id` | `job_id`, `status` (`compiled` or `needs_manual_review`), `compile_attempts`, `pdf_url` |
| `POST` | `/jobs/{job_id}/recompile` | Sandboxed compile of user-edited LaTeX | JSON: `{"tex_content": "..."}` | `success`, `pdf_url`, `svg_content`, `error`, `line`, `log` |
| `GET` | `/jobs/{job_id}` | Poll full job state, stage statuses, and artifact URLs | Path: `job_id` | `job_id`, `status`, `stages`, `metadata`, `tex_content`, `svg_content`, artifact URLs |
| `GET` | `/jobs` | List recent jobs | — | Array of job metadata summaries |
| `GET` | `/jobs/{job_id}/tex` | Fetch raw `generated.tex` plain text | Path: `job_id` | `text/plain` LaTeX source |
| `GET` | `/jobs/{job_id}/download/{file_type}` | Download artifact (`tex`, `pdf`, `svg`, `png`, `cleaned`) | Path: `job_id`, `file_type` | File attachment response |
| `GET` | `/jobs/{job_id}/debug` | Inspect raw, cleaned, structure, and TikZ debug JSON | Path: `job_id` | Diagnostic JSON |
| `GET` | `/jobs/{job_id}/debug/view` | HTML debug viewer for a job | Path: `job_id` | `text/html` |

## Example `curl` Workflow

```bash
# 1. Upload sketch and extract structure
curl -X POST "http://127.0.0.1:8000/upload?deruling_mode=auto&extract=true" \
  -F "file=@backend/eval_data/plain_sample_1.png"

# 2. Match template, generate TikZ, and compile PDF (replace <JOB_ID>)
curl -X POST "http://127.0.0.1:8000/jobs/<JOB_ID>/match"
curl -X POST "http://127.0.0.1:8000/jobs/<JOB_ID>/generate"
curl -X POST "http://127.0.0.1:8000/jobs/<JOB_ID>/compile"

# 3. Download compiled PDF
curl -L "http://127.0.0.1:8000/jobs/<JOB_ID>/download/pdf" -o output.pdf
```
