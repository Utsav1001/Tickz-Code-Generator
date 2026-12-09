# Sketch2TikZ

A diagram-to-code compiler that converts hand-drawn sketches, notebook photographs, and system architecture images into verified, editable LaTeX TikZ (`pgfplots`) code, standalone PDFs, and interactive Vector SVGs.

---

## Key Capabilities

- **Flowcharts**: Terminals (`start` / `end`), circular connectors (`circle`), decisions, I/O parallelograms, left/right parallel branches, feedback loops, and multi-column fan-out layouts.
- **Block & System Diagrams**: Variable-size blocks (`small` operator / `medium` / `large`), neutral Okabe-Ito-inspired styling, orthogonal (`-|` / `|-`) bus routing, bidirectional arrows, math-formatted labels (`$Q$`, `$\cdot$`, `$.^\top$`), and **dense-diagram mode** for 11–24 block architectures.
- **Function Plots**: Multi-curve equations, marked points, and symbolic $\pi$ / fraction X-axis ticks (`π/2`, `π`, `3π/2`, `2π`) via `pgfplots` and Vector SVG.
- **Automatic Ruling-Line Removal**: `Auto / On / Off` modes — detects periodic notebook ruling lines (`>= 5` rows, `> 70%` width coverage, `CV < 0.15`) and inpaints them while protecting dark ink, skipping clean/plain diagrams automatically.
- **Split-Image Pipeline**: Sends a minimally processed color image (`vlm_input.png`, `max_dim=1024`) to the Vision model to preserve thin connectors, while using the cleaned image (`cleaned.png`) for OpenCV contour geometry.
- **Interactive Workspace**: Dark-first SaaS UI with light theme toggle, Monaco LaTeX editor (`Ctrl+Enter` recompile), zoom/pan Vector SVG preview, and `.tex` / `.pdf` / `.svg` / `.png` exports.

---

## System Architecture

```mermaid
flowchart LR
    A["Upload Image<br/>(PNG / JPG / WebP)"] --> B["OpenCV Preprocess<br/>Deskew + Auto/On/Off Deruling"]
    B --> C["vlm_input.png<br/>(1024px, mild contrast)"]
    B --> D["cleaned.png<br/>(CV contours & boxes)"]
    C --> E["Structure Extraction<br/>(Qwen 3.8-27B Vision)"]
    D --> E
    E --> F{"Diagram Type"}
    F -->|Flowchart| G["Spine / Side-Branch /<br/>Multi-Column TikZ"]
    F -->|Block Diagram| H["2D BBox & Orthogonal<br/>Bus Router"]
    F -->|Function Plot| I["pgfplots + Symbolic<br/>π Tick Engine"]
    G --> J["pgvector Template Match<br/>& TikZ Synthesis"]
    H --> J
    I --> J
    J --> K["TeX Live Compile Loop<br/>(pdflatex + self-repair)"]
    K --> L["Vector SVG + PDF +<br/>Monaco TikZ Editor"]
```

### 7-Stage Execution Pipeline

| Stage | Module | Responsibility |
| :--- | :--- | :--- |
| 1. **Upload** | [`upload.py`](backend/app/routers/upload.py) | Persists raw sketch and initializes job telemetry. |
| 2. **Preprocess** | [`preprocess.py`](backend/app/processing/preprocess.py), [`deruling.py`](backend/app/processing/deruling.py) | Hough deskew, automatic periodic ruling-line removal with dark-ink protection, and split `vlm_input.png` / `cleaned.png` generation. |
| 3. **Extract** | [`vlm_extract.py`](backend/app/services/vlm_extract.py) | Classifies `flowchart` / `block_diagram` / `plot`; runs dense-diagram CV box tagging (`11–24` boxes), circle/edge recovery, schema validation, key rotation, and stage checkpointing (`dense_checkpoint.json`). |
| 4. **RAG Match** | [`db/`](backend/app/db) | Matches extracted graph structure against parametric OpenTikZ templates via `pgvector`. |
| 5. **Generate** | [`template_editor.py`](backend/app/services/template_editor.py) | Synthesizes standalone TikZ / `pgfplots` LaTeX source (`generated.tex`). |
| 6. **Compile** | [`routers/`](backend/app/routers) | Runs `pdflatex` standalone compilation with bounded error-repair retries. |
| 7. **Deliver** | [`render_svg.py`](backend/app/services/render_svg.py) | Generates crisp Vector SVG previews and `.tex`, `.pdf`, `.svg`, `.png` exports. |

---

## Repository Structure

```text
Tickz Code/
├── backend/
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint & router registration
│   │   ├── config.py              # Settings (Groq keys, Supabase, storage paths)
│   │   ├── processing/            # OpenCV deskewing, deruling, split-image prep
│   │   ├── routers/               # /upload, /jobs/{id}/match, /generate, /compile, /recompile
│   │   ├── schemas/               # Pydantic v2 schemas (DiagramStructure, PlotSpec)
│   │   ├── services/              # VLM extraction, TikZ synthesis, SVG renderer
│   │   └── db/                    # PostgreSQL / pgvector client
│   ├── eval_data/                 # Plain, ruled, and plot evaluation sketches
│   └── pyproject.toml             # Python dependencies
├── frontend/
│   ├── src/
│   │   ├── components/            # UploadForm, ResultView, LoadingAnimation, Toast, ui/
│   │   ├── hooks/                 # usePollJob telemetry hook
│   │   ├── App.jsx                # Application shell, modals, theme switcher
│   │   └── index.css              # Light/dark design tokens (Inter & JetBrains Mono)
│   └── package.json               # React 19 + Vite 8 + Tailwind CSS + Framer Motion
├── benchmark_photos/              # Additional benchmark plots, block diagrams & flowcharts
├── tests/                         # Unit and end-to-end pipeline tests
├── vendor/                        # Parametric OpenTikZ template catalog
├── docker-compose.yml             # Local PostgreSQL + pgvector container
└── README.md
```

---

## Local Setup

### 1. Backend (FastAPI + Python)
```bash
python -m venv venv
.\venv\Scripts\activate
pip install -r backend/requirements.txt  # or install from backend/pyproject.toml
```
Configure `backend/.env` with your `GROQ_API_KEY` (or comma-separated `GROQ_API_KEYS` for round-robin rotation) and optional Supabase/Postgres settings, then start the API server:
```bash
.\venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000 --reload
```

### 2. Frontend (React + Vite)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser (Vite proxies `/upload` and `/jobs` to `http://127.0.0.1:8000`).

---

## Benchmark Summary (10 Evaluation Flowcharts)

Evaluated on 5 plain-paper and 5 ruled-notebook flowcharts (`deruling_mode=auto`):

| Metric | Plain paper (5) | Ruled paper (5) | All sketches (10) |
| :--- | :--- | :--- | :--- |
| Compilation Success Rate | 100.0% (5 / 5) | 100.0% (5 / 5) | 100.0% (10 / 10) |
| First-Attempt Compilation | 100.0% (5 / 5) | 100.0% (5 / 5) | 100.0% (10 / 10) |
| Manual-Review Failures | 0 | 0 | 0 |
| Mean Compile Retries | 0.00 | 0.00 | 0.00 |
| Mean End-to-End Latency | 15.59 s | 17.67 s | 16.63 s |
