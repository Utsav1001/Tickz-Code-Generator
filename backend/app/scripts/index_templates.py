import os
import sys
import json
from pathlib import Path
from sqlalchemy import text

# Add project root to sys.path
project_root = Path(__file__).resolve().parent.parent.parent.parent
if str(project_root) not in sys.path:
    sys.path.insert(0, str(project_root))

from backend.app.config import settings
from backend.app.services.embeddings import embed_text
from backend.app.db.session import engine, SessionLocal, Base, init_db
from backend.app.db.models import TemplateEmbedding


def build_template_description(meta: dict) -> str:
    """
    Construct a dense, semantically rich description string from template metadata,
    tags, and edit contract for high-accuracy embedding similarity search.
    """
    parts = []
    
    name = meta.get("name", "")
    if name:
        parts.append(f"Template Name: {name}")
        
    desc = meta.get("description", "")
    if desc:
        parts.append(f"Description: {desc}")
        
    tags = meta.get("tags", [])
    if tags:
        parts.append(f"Tags: {', '.join(tags)}")
        
    domain = meta.get("domain", [])
    if domain:
        parts.append(f"Domain: {', '.join(domain)}")
        
    contract = meta.get("edit_contract", {})
    if contract:
        node_naming = contract.get("node_naming", "")
        if node_naming:
            parts.append(f"Node Structure: {node_naming}")
            
        styles = contract.get("styles", [])
        if styles:
            parts.append(f"Styles: {', '.join(styles)}")
            
        operations = contract.get("operations", [])
        if operations:
            op_summaries = [f"{op.get('id', '')}: {op.get('summary', '')}" for op in operations]
            parts.append(f"Operations: {'; '.join(op_summaries)}")
            
    return "\n".join(parts)


def index_all_templates(templates_dir: Path = None):
    """
    Read all vendor/opentikz/templates/*/meta.json files, embed their descriptions,
    and upsert into the TemplateEmbedding database table and local cache.
    """
    if templates_dir is None:
        templates_dir = project_root / "vendor" / "opentikz" / "templates"
        
    if not templates_dir.exists():
        raise FileNotFoundError(f"Templates directory not found at: {templates_dir}")
        
    # Find all meta.json files
    meta_files = list(templates_dir.glob("*/*.meta.json")) + list(templates_dir.glob("*/meta.json"))
    meta_files = sorted(list(set(meta_files)))
    
    if not meta_files:
        print(f"Warning: No *.meta.json files found in {templates_dir}")
        return []

    print(f"Discovered {len(meta_files)} OpenTikZ templates to index.")
    
    # Initialize DB (vector extension and tables)
    init_db()
    
    indexed_records = []
    
    db_connected = False
    db = None
    try:
        db = SessionLocal()
        # Test query
        db.query(TemplateEmbedding).first()
        db_connected = True
    except Exception as e:
        print(f"Notice: Live DB connection not available ({e}). Using local embedding store.")
        if db:
            db.close()
            db = None
    
    for meta_file in meta_files:
        template_name = meta_file.parent.name
        with open(meta_file, "r", encoding="utf-8") as f:
            meta = json.load(f)
            
        desc_text = build_template_description(meta)
        embedding_vec = embed_text(desc_text)
        
        indexed_records.append({
            "template_name": template_name,
            "display_name": meta.get("name", template_name),
            "description_text": desc_text,
            "embedding": embedding_vec,
            "requires": meta.get("requires", []),
            "tags": meta.get("tags", [])
        })
        
        if db:
            try:
                # Upsert into database table
                existing = db.query(TemplateEmbedding).filter(TemplateEmbedding.template_name == template_name).first()
                if existing:
                    existing.description_text = desc_text
                    existing.embedding = embedding_vec
                else:
                    new_entry = TemplateEmbedding(
                        template_name=template_name,
                        description_text=desc_text,
                        embedding=embedding_vec
                    )
                    db.add(new_entry)
                db.commit()
            except Exception as e:
                db.rollback()
                print(f"DB insert note for {template_name}: {e}")
                
        print(f" Indexed template: '{template_name}' ({meta.get('name')}) - Vector dim: {len(embedding_vec)}")
        
    if db:
        db.close()
        
    # Also save local JSON cache for fast in-memory / zero-overhead retrieval
    cache_path = settings.storage_dir / "indexed_templates.json"
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(indexed_records, f, indent=2)
        
    print(f"\n Successfully indexed {len(indexed_records)} templates.")
    print(f" Cache saved to: {cache_path}")
    return indexed_records


if __name__ == "__main__":
    index_all_templates()
