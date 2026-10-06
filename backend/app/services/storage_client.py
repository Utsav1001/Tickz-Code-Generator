import os
from pathlib import Path
from typing import Union, Optional, Dict, Any

from ..config import settings

# Global Supabase client instance
_supabase_client = None


def get_supabase_client():
    """Retrieve or lazily initialize the Supabase client."""
    global _supabase_client
    if _supabase_client is not None:
        return _supabase_client
        
    url = settings.supabase_url
    key = settings.supabase_key
    
    if url and key:
        try:
            from supabase import create_client
            _supabase_client = create_client(url, key)
            
            # Ensure storage bucket exists
            bucket_name = settings.supabase_bucket
            try:
                buckets = _supabase_client.storage.list_buckets()
                existing_names = [b.name for b in buckets] if hasattr(buckets[0], 'name') else [b.get('name') for b in buckets if isinstance(b, dict)]
                if bucket_name not in existing_names:
                    _supabase_client.storage.create_bucket(bucket_name, options={"public": True})
            except Exception:
                pass
                
            return _supabase_client
        except Exception:
            return None
    return None


def save_job_file(
    job_id: str,
    filename: str,
    data: Union[Path, bytes, str],
    content_type: str = "application/octet-stream"
) -> str:
    """
    Save a job artifact to local storage and synchronously upload to Supabase Storage if configured.
    
    Returns:
        str: Accessible URL (Supabase public URL or local static storage URL)
    """
    job_dir = settings.storage_dir / job_id
    job_dir.mkdir(parents=True, exist_ok=True)
    local_path = job_dir / filename
    
    # Write to local disk cache
    if isinstance(data, Path):
        with open(data, "rb") as sf:
            bytes_data = sf.read()
        if str(data) != str(local_path):
            with open(local_path, "wb") as df:
                df.write(bytes_data)
    elif isinstance(data, str):
        bytes_data = data.encode("utf-8")
        with open(local_path, "w", encoding="utf-8") as df:
            df.write(data)
    elif isinstance(data, bytes):
        bytes_data = data
        with open(local_path, "wb") as df:
            df.write(data)
    else:
        raise ValueError("Unsupported data type for save_job_file.")

    # Upload to Supabase Storage if credentials are configured
    client = get_supabase_client()
    if client:
        try:
            storage_path = f"{job_id}/{filename}"
            bucket = settings.supabase_bucket
            # Upsert file into bucket
            client.storage.from_(bucket).upload(
                path=storage_path,
                file=bytes_data,
                file_options={"content-type": content_type, "upsert": "true"}
            )
            # Retrieve public URL
            public_url = client.storage.from_(bucket).get_public_url(storage_path)
            return public_url
        except Exception:
            pass

    return f"/storage/{job_id}/{filename}"


def get_job_file_url(job_id: str, filename: str) -> str:
    """Get the URL for a job file (prioritizes local /storage/ URL for reliable rendering)."""
    local_path = settings.storage_dir / job_id / filename
    if local_path.exists():
        return f"/storage/{job_id}/{filename}"

    client = get_supabase_client()
    if client:
        try:
            storage_path = f"{job_id}/{filename}"
            return client.storage.from_(settings.supabase_bucket).get_public_url(storage_path)
        except Exception:
            pass
    return f"/storage/{job_id}/{filename}"


def read_job_file(job_id: str, filename: str) -> Optional[bytes]:
    """Read file bytes from local disk or fetch from Supabase Storage."""
    local_path = settings.storage_dir / job_id / filename
    if local_path.exists():
        with open(local_path, "rb") as f:
            return f.read()
            
    client = get_supabase_client()
    if client:
        try:
            storage_path = f"{job_id}/{filename}"
            data = client.storage.from_(settings.supabase_bucket).download(storage_path)
            # Cache locally
            local_path.parent.mkdir(parents=True, exist_ok=True)
            with open(local_path, "wb") as f:
                f.write(data)
            return data
        except Exception:
            pass
    return None
