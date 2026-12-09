# Sketch2TikZ

A diagram-to-code compiler that converts photographs and scans of hand-drawn flowcharts, block diagrams, and function plots into verified, editable LaTeX TikZ (`pgfplots`) code, standalone PDFs, and Vector SVGs.

Instead of asking a vision model to write raw LaTeX directly, Sketch2TikZ constrains the model to emit schema-validated JSON (`DiagramStructure` or `PlotSpec`). Deterministic Python layout engines then synthesize balanced, compilable TikZ code, while bounded extraction and compilation repair loops catch syntax or schema errors before delivery.

## Table of Contents

- [Demo](#demo)
- [Features](#features)
- [How It Works](#how-it-works)
- [Architecture and Tech Stack](#architecture-and-tech-stack)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Configuration](#configuration)
- [Usage](#usage)
- [Supported Diagrams and Limitations](#supported-diagrams-and-limitations)
- [Testing and Evaluation](#testing-and-evaluation)
- [Security Notes](#security-notes)
- [Deployment](#deployment)
- [Roadmap](#roadmap)
- [Contributing, License and Acknowledgements](#contributing-license-and-acknowledgements)
- [Author](#author)

---

## Demo

> **Screenshots pending**: Add the three PNG captures below under `docs/images/` to render them in this section.

| View | Expected Asset Path |
| :--- | :--- |
| Upload Workspace | `docs/images/01-upload-workspace.png` |
| Sketch-to-Output Split View | `docs/images/02-sketch-to-output.png` |
| Interactive TikZ Editor & SVG Zoom | `docs/images/03-tikz-editor.png` |

Example inputs available in the repository:

| Diagram Type | Sample Input in Repo | Generated Output |
| :--- | :--- | :--- |
| Flowchart | [`backend/eval_data/ruled_sample_1.png`](backend/eval_data/ruled_sample_1.png) | Standalone TikZ flowchart + Vector SVG + PDF |
| Block Diagram | [`benchmark_photos/05_block_attention_architecture.png`](benchmark_photos/05_block_attention_architecture.png) | 2D orthogonal-routed block diagram + Vector SVG |
| Function Plot | [`benchmark_photos/01_plot_ml_activations.png`](benchmark_photos/01_plot_ml_activations.png) | `pgfplots` multi-curve plot + Vector SVG |

---

## Features

**Extraction**
- Classifies uploaded images into `flowchart`, `block_diagram`, or `plot` (`qwen/qwen3.8-27b` via Groq).
- Enforces Pydantic v2 schemas (`DiagramStructure`, `PlotSpec`) with a 3-retry validation repair loop.
- Detects dense block diagrams (`11–24` OpenCV boxes) and runs numbered-box tagging + edges-only extraction with truncation detection.
- Rotates across multiple Groq API keys with per-key cooldown tracking and `dense_checkpoint.json` stage recovery.

**Layout and Generation**
- Generates flowchart TikZ with vertical spine, left/right side branches, feedback loops, and 2D multi-column fan-out layouts.
- Generates 2D block diagrams with normalized `bbox` sizing, `small` operator styling, `0.1cm` grid snapping, and `-|` / `|-` orthogonal routing.
- Generates `pgfplots` function plots with symbolic $\pi$ / fraction X-axis ticks (`π/2`, `π`, `3π/2`, `2π`) and marked points.

**Reliability**
- Splits preprocessing into `vlm_input.png` (`max_dim=1024`, mild contrast) for vision extraction and `cleaned.png` for OpenCV contours.
- Automatic `Auto / On / Off` notebook ruling-line removal with dark-ink protection.
- Bounded 3-attempt `pdflatex` / `latexmk` compile-and-repair loop (`compile_and_self_correct`), falling back to `needs_manual_review` on failure.

**Web App**
- React 19 + Vite workspace with dark primary theme, light theme toggle, and `Guide` / `Contact` modals.
- 7-stage live job status polling, zoom/pan Vector SVG preview, Monaco TikZ editor (`Ctrl+Enter` recompile), and `.tex` / `.pdf` / `.svg` / `.png` downloads.
- Interactive **Visual Diagram Editor (Beta)** (`@xyflow/react`) at `/editor/:jobId` and scratch mode (`Open Visual Editor`) with SVG shape symbol palette, `0.1 cm` grid snap, arrow direction/style/anchor editing, undo/redo, auto-layout, live LaTeX compile preview, and a **Plot Spec Editor (Beta)** for `pgfplots` expressions and marked points.

---

## How It Works

```mermaid
flowchart LR
    A["1. Upload<br/>POST /upload"] --> B["2. Preprocess<br/>Deskew + Auto/On/Off Deruling"]
    B --> C["vlm_input.png"]
    B --> D["cleaned.png"]
    C --> E["3. Extract<br/>Qwen 3.8-27B + Pydantic"]
    D --> E
    E -->|Validation error| E
    E --> F["4. RAG Match<br/>pgvector + all-MiniLM-L6-v2"]
    F --> G["5. Generate<br/>Deterministic TikZ / pgfplots"]
    G --> H["6. Compile<br/>pdflatex / latexmk"]
    H -->|Compile error, max 3| I["Edit Planner Repair"]
    I --> G
    H -->|Success| J["7. Deliver<br/>PDF + Vector SVG + Exports"]
```

1. **Upload & Preprocess**: Saves the raw image, estimates skew via Hough lines, runs `Auto / On / Off` periodic ruling-line removal, and writes `vlm_input.png` and `cleaned.png`.
2. **Constrained Extraction**: The VLM outputs strict JSON (`DiagramStructure` or `PlotSpec`). Invalid JSON or schema errors trigger up to `3` corrective retries. Dense block diagrams (`11–24` CV boxes) use numbered box tagging and an edges-only pass.
3. **Template Matching & Deterministic Generation**: `serialize_structure_to_query` embeds the graph with `all-MiniLM-L6-v2` (384-dim) and queries OpenTikZ templates in `pgvector` (or local `indexed_templates.json`), then deterministic Python generators emit `generated.tex`.
4. **Compile-Repair Loop & Delivery**: `compile_and_self_correct` runs `latexmk` / `pdflatex` (up to `3` attempts, invoking `edit_planner.py` on failure) and produces `output.pdf` alongside Vector SVG previews.

For a deeper technical breakdown, see [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md).

---

## Architecture and Tech Stack

| Layer | Technology | Purpose |
| :--- | :--- | :--- |
| Frontend | React 19, Vite 8, Tailwind CSS 3.4, Framer Motion, Monaco Editor | Upload workspace, live telemetry, zoomable SVG, and LaTeX editor |
| Backend | FastAPI, Pydantic v2, Uvicorn (`uv`) | REST API, schema validation, and pipeline orchestration |
| Vision Model | `qwen/qwen3.8-27b` via Groq API | Diagram classification, node/edge extraction, and `PlotSpec` parsing |
| Embeddings | `sentence-transformers` (`all-MiniLM-L6-v2`, 384-dim) | Semantic template matching with deterministic local fallback |
| Vector Store | PostgreSQL 16 + `pgvector` (`pgvector/pgvector:pg16`) | OpenTikZ template similarity search |
| Computer Vision | OpenCV (`opencv-python`) | Deskewing, periodic ruling-line removal, contour box & circle detection |
| LaTeX Toolchain | TeX Live (`pdflatex` / `latexmk`), `texlive/texlive:latest-small` | Standalone PDF compilation and repair loop |
| Storage | Local filesystem (`backend/storage/`) + optional Supabase Storage | Per-job artifacts (`.png`, `.json`, `.tex`, `.pdf`) |
| Containers | Docker & Docker Compose | Local `pgvector` database and containerized TeX compiler |

---

## Project Structure

```text
Tickz Code/
├── backend/
│   ├── app/
│   │   ├── processing/    # Deskewing, Auto/On/Off deruling, split-image preparation
│   │   ├── routers/       # FastAPI routes (/upload, /jobs/*)
│   │   ├── schemas/       # Pydantic v2 models (DiagramStructure, PlotSpec)
│   │   ├── services/      # VLM extraction, TikZ/pgfplots generators, SVG renderer, sandboxed compile
│   │   └── db/            # SQLAlchemy + pgvector session and models
│   ├── eval_data/         # 10 flowchart & 8 plot evaluation images
│   ├── scripts/           # Evaluation runner and verification scripts
│   ├── Dockerfile         # Python 3.11 + uv backend container
│   └── pyproject.toml     # Backend dependencies
├── compiler/              # TeX Live container image for isolated LaTeX compilation
├── docs/                  # Architecture, API, and evaluation documentation
├── frontend/              # React 19 + Vite 8 web application
├── tests/                 # Unit and end-to-end pytest suite + sample images
├── vendor/opentikz/       # Vendored OpenTikZ templates, catalog, and attribution
└── docker-compose.yml     # Local pgvector Postgres + TeX Live compiler services
```

---

## Getting Started

### Prerequisites

- Python `>= 3.11` and [`uv`](https://docs.astral.sh/uv/)
- Node.js `>= 18` and `npm`
- Docker (for `pgvector` PostgreSQL and optional containerized TeX Live)
- Local TeX Live (`pdflatex` / `latexmk` on `PATH`) or Docker compiler container
- Groq API key (`GROQ_API_KEY`)

### 1. Database (PostgreSQL + pgvector)

```bash
docker compose up -d db
```

### 2. Backend (`uv`)

```bash
cp .env.example .env
# Edit .env and set GROQ_API_KEY (and DATABASE_URL if not using local docker-compose defaults)

uv sync --project backend
uv run --project backend uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

- **Windows (PowerShell)**: `Copy-Item .env.example .env`
- **OpenTikZ Template Catalog**: `vendor/opentikz/catalog.json` and `backend/storage/indexed_templates.json` are included in the repository; the backend falls back to the local catalog when Postgres is unavailable.

### 3. Frontend (`npm`)

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`. Vite proxies `/upload` and `/jobs` to `http://127.0.0.1:8000`.

### 4. TeX Live Installation

- **Linux (Ubuntu/Debian)**: `sudo apt-get install texlive-latex-base texlive-pictures texlive-pgfplots latexmk`
- **macOS**: `brew install --cask mactex-no-gui`
- **Windows**: Install [TeX Live](https://tug.org/texlive/windows.html) or [MiKTeX](https://miktex.org/) and ensure `pdflatex` is on `PATH`, or use `docker compose up -d compiler`.

---

## Configuration

Variables from `.env.example` (plus multi-key rotation variables read by `backend/app/config.py`):

| Variable | Required | Description | Example Placeholder |
| :--- | :--- | :--- | :--- |
| `GROQ_API_KEY` | Yes | Primary Groq API key for `qwen/qwen3.8-27b` | `gsk_your_groq_api_key_here` |
| `GROQ_API_KEY_2` | Optional | Secondary Groq key for round-robin rotation *(missing from `.env.example`)* | `gsk_your_second_key_here` |
| `GROQ_API_KEY_3` | Optional | Tertiary Groq key for round-robin rotation *(missing from `.env.example`)* | `gsk_your_third_key_here` |
| `GROQ_API_KEYS` | Optional | Comma-separated Groq keys *(missing from `.env.example`)* | `gsk_key1,gsk_key2` |
| `DATABASE_URL` | Optional | PostgreSQL + `pgvector` connection string | `postgresql://postgres:postgrespassword@localhost:5432/sketch2tikz` |
| `SUPABASE_URL` | Optional | Supabase project URL for remote artifact sync | `https://your-project-id.supabase.co` |
| `SUPABASE_KEY` | Optional | Supabase anon or service key | `your-supabase-key` |
| `SUPABASE_BUCKET` | Optional | Supabase storage bucket name (default: `sketch2tikz-storage`) | `sketch2tikz-storage` |

---

## Usage

Upload a diagram via the web UI or `curl` (`deruling_mode=auto|on|off`):

```bash
curl -X POST "http://127.0.0.1:8000/upload?deruling_mode=auto&extract=true" \
  -F "file=@backend/eval_data/plain_sample_1.png"
```

Core endpoints (full reference in [`docs/API.md`](docs/API.md)):

| Method | Path | Purpose |
| :--- | :--- | :--- |
| `POST` | `/upload` | Upload image, preprocess, and extract graph/plot JSON |
| `GET` / `POST` | `/jobs/{job_id}/match` | Match structure against OpenTikZ templates |
| `GET` / `POST` | `/jobs/{job_id}/generate` | Generate standalone `generated.tex` and SVG |
| `GET` / `POST` | `/jobs/{job_id}/compile` | Compile PDF with up to 3 repair attempts |
| `POST` | `/jobs/{job_id}/recompile` | Sandboxed compile of user-edited TikZ source |
| `POST` | `/jobs/scratch` | Create a starter scratchpad job for direct visual editing |
| `PUT` | `/jobs/{job_id}/diagram` | Validate and save edited diagram/plot JSON (versioned) |
| `POST` | `/jobs/{job_id}/tikz` | Generate faithful TikZ from saved JSON (`?compile=true` compiles) |
| `POST` | `/jobs/{job_id}/autolayout` | Re-run tidy layered layout on the saved diagram JSON |
| `GET` | `/jobs/{job_id}/download/{file_type}` | Download `tex`, `pdf`, `svg`, `png`, or `cleaned` |

---

## Supported Diagrams and Limitations

- **Supported types**: `flowchart`, `block_diagram`, and `plot` (`linear`, `polynomial`, `sin`, `cos`, `tan`, `exp`, `log`, `abs`, `expression`).
- **Node-count limits**: Flowcharts work best up to ~10–15 nodes. Dense block diagrams (`11–24` CV-detected boxes) use numbered-box mode; diagrams with `> 24` detected boxes fall back to standard single-pass extraction, which can hit Groq's 1,000-OTPM output cap.
- **Photo & handwriting constraints**: Faint pencil strokes, heavy shadows, or vertical ruling lines can degrade contour detection. Dark ink on plain or horizontally ruled paper works best.
- **Explicit failure states**: Unsupported image types (`confidence > 0.85`), truncated dense-edge responses (`finish_reason == "length"`), or dense diagrams with fewer than half the expected connections (`"diagram too complex"`) fail explicitly instead of rendering fabricated output.

---

## Testing and Evaluation

Run the backend test suite and frontend production build:

```bash
uv run --project backend pytest tests/
cd frontend && npm run build
```

Run the end-to-end evaluation script (`backend/scripts/evaluate.py`):

```bash
uv run --project backend python backend/scripts/evaluate.py
```

Latest observed benchmark run on 10 flowchart sketches (`backend/eval_data/plain_sample_1..5.png` and `ruled_sample_1..5.png`, `2026-12-09`, `deruling_mode=auto`):
- **Compilation Success Rate**: `100.0% (10 / 10)` (`100.0%` first-attempt, `0` compile retries, `0` manual-review failures)
- **Mean End-to-End Latency**: `16.63 s` (`15.59 s` plain paper, `17.67 s` ruled paper)

See [`docs/EVALUATION.md`](docs/EVALUATION.md) for per-sketch timings and metric definitions.

---

## Security Notes

User-edited LaTeX submitted to `POST /jobs/{job_id}/recompile` is sanitized and sandboxed in `backend/app/services/recompile_service.py`:
- Maximum source size enforced at `50 KB`.
- Blocks dangerous macros via regex: `\input`, `\include`, `\openin`, `\openout`, `\write18`, `\immediate\write`.
- Invokes `pdflatex` / `latexmk` in an isolated temporary directory with `-no-shell-escape`, `-openin_any=p`, `-openout_any=p`, and a `15s` execution timeout.

---

## Deployment

The repository includes container definitions for self-hosted / Docker deployment:
- `backend/Dockerfile` (`python:3.11-slim` + `uv`, exposes port `8000`)
- `compiler/Dockerfile` (`texlive/texlive:latest-small` with `latexmk` and `dvisvgm`)
- `docker-compose.yml` (`pgvector/pgvector:pg16` + compiler service)

No platform-specific PaaS manifests (`vercel.json`, `render.yaml`, `railway.json`) are configured in the repository. When deploying on Groq's free on-demand tier, note the `1,000` OTPM, `8,000` TPM, and `200,000` TPD rate limits on `qwen/qwen3.8-27b`.

---

## Roadmap

- [ ] Support dense diagrams beyond 24 blocks without hitting single-call output token caps
- [ ] Migrate multi-column flowchart placement to a general layered Sugiyama-style DAG layout
- [ ] Add support for additional diagram classes (state machines, sequence diagrams, circuit schematics)
- [ ] Add automated evaluation coverage for `benchmark_photos/` plots and block diagrams

---

## Contributing, License and Acknowledgements

- **Contributing**: See [`CONTRIBUTING.md`](CONTRIBUTING.md).
- **License**: No `LICENSE` file is currently present in this repository *(license choice pending)*.
- **OpenTikZ**: Parametric templates in `vendor/opentikz/` are sourced from [OpenTikZ](https://github.com/opentikz/opentikz) (graphics under **CC0 1.0**, tooling under **MIT**; see [`vendor/opentikz/ATTRIBUTION.md`](vendor/opentikz/ATTRIBUTION.md)).
- **Related Work**: Inspired by the SketikZ sketch-to-TikZ dataset and research.
- **Acknowledgements**: Thanks to *[Faculty Guide Name]* for project guidance and review.

---

## Author

**Utsav Vadaliya**
- GitHub: [github.com/Utsav1001](https://github.com/Utsav1001)
- LinkedIn: *[linkedin.com/in/utsav-vadaliya/](https://linkedin.com/in/utsav-vadaliya/)*
