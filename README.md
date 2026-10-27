# Sketch2TikZ

An autonomous, production-grade compiler translating hand-drawn diagram sketches into verified, accessible LaTeX TikZ code using OpenCV morphological deruling, Groq vision graph extraction, pgvector template retrieval, and TeX Live self-correction loops.

---

## Architecture Overview

```
sketch2tikz/
├── backend/                       # FastAPI Python 3.11 Backend
│   ├── app/
│   │   ├── main.py                # FastAPI entrypoint, middleware, & router registry
│   │   ├── config.py              # Application settings (Supabase, Groq, storage)
│   │   ├── routers/               # API endpoints (/upload, /match, /generate, /compile, /jobs)
│   │   ├── services/              # Pipeline logic (deruling, VLM, RAG, LaTeXmk, stage tracking)
│   │   ├── schemas/               # Pydantic v2 schemas for diagrams, nodes, and edges
│   │   └── db/                    # PostgreSQL / pgvector embeddings database client
│   ├── storage/                   # Local artifact storage (cleaned sketches, .tex, .pdf, .svg)
│   └── pyproject.toml             # Python dependencies and build config
├── frontend/                      # Production React 19 + Vite 8 Single-Page Application
│   ├── src/
│   │   ├── components/            # UI components (LivePipelineTracker, ResultView, UploadForm, Toast)
│   │   ├── hooks/                 # Custom hooks (usePollJob with snappy telemetry)
│   │   └── App.jsx                # Main application shell & state orchestration
│   └── package.json               # Frontend dependencies & scripts
├── docs/                          # Project documentation & presentation deliverables
│   ├── deliverables/              # Slides (.pptx), progress report (.docx), interview guide
│   └── scripts/                   # Generator scripts for documentation & slides
├── compiler/                      # TeX Live / LaTeX compilation container setup
├── tests/                         # Comprehensive unit & end-to-end integration test suites
├── vendor/                        # Parametric OpenTikZ templates & metadata catalog
├── docker-compose.yml             # Local pgvector PostgreSQL container orchestration
└── README.md                      # Project documentation
```

---

## 7-Stage Live Execution Pipeline

| Stage | Name | Technical Component | Description |
|:---:|:---|:---|:---|
| **01** | **Upload** | Binary Ingest | Validates and persists uploaded raw sketch photograph |
| **02** | **Preprocess** | OpenCV Inpainting | Morphological deskewing and notebook ruling line removal |
| **03** | **VLM Extract** | Groq Qwen 3.8-27b | Topological graph extraction: nodes, labels, and directional edges |
| **04** | **RAG Match** | pgvector Cosine | Vector embedding similarity classification against OpenTikZ templates |
| **05** | **Generate** | Okabe-Ito Synthesis | Generates color-accessible, parameterized standalone TikZ code |
| **06** | **Compile** | LaTeXmk Engine | Multi-turn compilation with bounded 3-attempt self-correction loops |
| **07** | **Deliver** | Multi-Format Export | Vector SVG, high-res PNG, standalone PDF, and `.tex` bundle |

---

## Getting Started

### 1. Database Setup
Start the pgvector PostgreSQL database:
```bash
docker compose up -d
```

### 2. Backend Setup
```bash
# Activate virtual environment
.\venv\Scripts\activate   # Windows
source venv/bin/activate  # macOS / Linux

# Run FastAPI development server
uvicorn backend.app.main:app --reload --port 8000
```
- API Documentation: `http://localhost:8000/docs`
- Health check: `http://localhost:8000/health`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## Evaluation & Tests

Run full test suite:
```bash
pytest tests/ -v
```

Run end-to-end pipeline verification:
```bash
python tests/run_full_pipeline_e2e.py
```

---

## Licenses & Attribution
Vendored OpenTikZ assets are maintained under CC0-1.0 (graphics/templates) and MIT (tooling/code). See [vendor/opentikz/ATTRIBUTION.md](vendor/opentikz/ATTRIBUTION.md) for details.

