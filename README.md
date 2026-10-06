# Sketch2TikZ

A pipeline that converts photos of hand-drawn flowcharts and block diagrams into compilable, high-quality TikZ code using pre-verified templates from OpenTikZ instead of unconstrained raw LLM code generation.

## Project Structure

```
sketch2tikz/
├── backend/                  # FastAPI backend
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py           # FastAPI entrypoint with /health
│   │   └── config.py         # Application settings
│   ├── storage/              # Storage for sketches and generated outputs
│   ├── requirements.txt      # Python dependencies
│   └── Dockerfile            # Container build for backend
├── frontend/                 # Vite + React web interface
├── vendor/
│   └── opentikz/             # Vendored OpenTikZ templates & catalog
│       ├── templates/        # Parametric TikZ templates
│       ├── catalog.json      # Metadata catalog for templates/examples/icons
│       └── ATTRIBUTION.md    # Source and licensing attribution
├── docker-compose.yml        # pgvector/pgvector database setup
├── .env.example              # Environment variables template
└── README.md
```

## Getting Started

### 1. Database
Start the pgvector PostgreSQL database:
```bash
docker compose up -d
```

### 2. Backend Setup
Create a virtual environment, install dependencies, and run the FastAPI server:
```bash
cd backend
python -m venv venv
# On Windows:
.\venv\Scripts\activate
# On Linux/macOS:
source venv/bin/activate

pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Health check endpoint: `http://localhost:8000/health`

### 3. Frontend Setup
```bash
cd frontend
npm install
npm run dev
```

## Licenses & Attribution
Vendored OpenTikZ assets are maintained under CC0-1.0 (graphics/templates) and MIT (tooling/code). See [vendor/opentikz/ATTRIBUTION.md](vendor/opentikz/ATTRIBUTION.md) for details.
