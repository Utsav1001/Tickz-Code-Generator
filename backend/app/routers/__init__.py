# backend/app/routers/__init__.py
from .upload import router as upload_router
from .debug import router as debug_router
from .structure import router as structure_router
from .match import router as match_router
from .generate import router as generate_router
from .compile import router as compile_router
from .jobs import router as jobs_router

__all__ = ["upload_router", "debug_router", "structure_router", "match_router", "generate_router", "compile_router", "jobs_router"]
