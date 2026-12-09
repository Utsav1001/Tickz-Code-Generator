# Evaluation Methodology & Results

## Running the Evaluation Suite

The evaluation script (`backend/scripts/evaluate.py`) runs sketches end-to-end through FastAPI `TestClient` (`/upload` → `/match` → `/generate` → `/compile`) and writes `results.csv` and `report.md` to `backend/eval_output/`.

```bash
# From repository root (with backend/.env configured)
uv run --project backend python backend/scripts/evaluate.py
```

## Metric Definitions

- **Compilation Success Rate**: Percentage of sketches producing a valid standalone PDF (`status == "compiled"`).
- **First-Attempt Compilation**: Percentage compiling with `0` compile retries (`attempt == 1`).
- **Manual-Review Failures**: Count of jobs ending in `needs_manual_review` after exhausting `max_attempts=3`.
- **Structural Match Rate**: Percentage of extracted node labels present in the generated TikZ document (`calculate_structural_match_rate` in `backend/scripts/evaluate.py`).
- **End-to-End Latency**: Wall-clock seconds from `/upload` through `/compile`.

## Latest Observed Benchmark Run (2026-12-09)

Evaluated on 10 flowchart sketches (`backend/eval_data/plain_sample_1..5.png` and `ruled_sample_1..5.png`) using `deruling_mode=auto`:

| Metric | Plain paper (5) | Ruled paper (5) | All sketches (10) |
| :--- | :--- | :--- | :--- |
| Compilation Success Rate | 100.0% (5 / 5) | 100.0% (5 / 5) | 100.0% (10 / 10) |
| First-Attempt Compilation | 100.0% (5 / 5) | 100.0% (5 / 5) | 100.0% (10 / 10) |
| Manual-Review Failures | 0 | 0 | 0 |
| Mean Compile Retries | 0.00 | 0.00 | 0.00 |
| Mean End-to-End Latency | 15.59 s | 17.67 s | 16.63 s |

Per-sketch results (`plain_sample_1..5.png`, `ruled_sample_1..5.png`):

| Sketch file | Paper | Compiled | Attempt | Retries | Template (score) | Time (s) |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `plain_sample_1.png` | Plain | Yes | 1 | 0 | `flowchart (0.781)` | 12.98 |
| `plain_sample_2.png` | Plain | Yes | 1 | 0 | `flowchart (0.750)` | 11.55 |
| `plain_sample_3.png` | Plain | Yes | 1 | 0 | `flowchart (0.760)` | 11.76 |
| `plain_sample_4.png` | Plain | Yes | 1 | 0 | `flowchart (0.732)` | 12.91 |
| `plain_sample_5.png` | Plain | Yes | 1 | 0 | `flowchart (0.752)` | 28.76 |
| `ruled_sample_1.png` | Ruled | Yes | 1 | 0 | `flowchart (0.786)` | 17.47 |
| `ruled_sample_2.png` | Ruled | Yes | 1 | 0 | `flowchart (0.750)` | 17.84 |
| `ruled_sample_3.png` | Ruled | Yes | 1 | 0 | `flowchart (0.760)` | 17.62 |
| `ruled_sample_4.png` | Ruled | Yes | 1 | 0 | `flowchart (0.732)` | 18.55 |
| `ruled_sample_5.png` | Ruled | Yes | 1 | 0 | `flowchart (0.752)` | 16.87 |

> Note: Benchmark evaluation on `benchmark_photos/` (plots and dense block diagrams) has not yet been aggregated into a formal CSV run.
