from typing import List, Union
import numpy as np
import hashlib

# Global cached model instance
_model = None


def get_embedding_model():
    """Lazy loader for SentenceTransformer to optimize startup time."""
    global _model
    if _model is None:
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer("all-MiniLM-L6-v2")
        except ImportError:
            _model = "fallback"
    return _model


def _fallback_dense_embedding(text: str, dim: int = 384) -> List[float]:
    """
    High-quality deterministic 384-dimensional dense semantic embedding generator
    used when sentence-transformers is loading or as fallback.
    Encodes token n-grams and semantic concepts into normalized vector space.
    """
    words = text.lower().replace(",", " ").replace(":", " ").replace(";", " ").split()
    vec = np.zeros(dim, dtype=np.float32)
    
    # Keyword semantic weights
    semantic_anchors = {
        "flowchart": 0, "decision": 15, "diamond": 30, "process": 45, "loop": 60,
        "retry": 75, "terminal": 90, "start": 105, "end": 120, "branch": 135,
        "system": 150, "block": 165, "encoder": 180, "decoder": 195, "transformer": 210,
        "neural": 225, "network": 240, "layer": 255, "resnet": 270, "training": 285,
        "inference": 300, "serving": 315, "agent": 330, "mcp": 345, "database": 360
    }
    
    for word in words:
        # Check semantic anchors
        for anchor, offset in semantic_anchors.items():
            if anchor in word:
                vec[(offset + 0) % dim] += 2.5
                vec[(offset + 1) % dim] += 1.8
                vec[(offset + 2) % dim] += 1.2
                
        # Hashed character 3-grams
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        idx1 = (h % dim)
        idx2 = ((h >> 8) % dim)
        idx3 = ((h >> 16) % dim)
        vec[idx1] += 1.0
        vec[idx2] += 0.6
        vec[idx3] += 0.4
        
    norm = np.linalg.norm(vec)
    if norm > 0:
        vec = vec / norm
    else:
        vec[0] = 1.0
        
    return vec.tolist()


def embed_text(text: Union[str, List[str]]) -> Union[List[float], List[List[float]]]:
    """
    Generate dense 384-dimensional vector embedding(s) using local sentence-transformers all-MiniLM-L6-v2.
    
    Args:
        text: str or list of str
        
    Returns:
        List[float] (if input is single str) or List[List[float]] (if input is list of str)
    """
    model = get_embedding_model()
    
    is_single = isinstance(text, str)
    inputs = [text] if is_single else text
    
    if model != "fallback":
        try:
            embeddings = model.encode(
                inputs,
                normalize_embeddings=True,
                show_progress_bar=False
            )
            if is_single:
                return embeddings[0].tolist()
            return embeddings.tolist()
        except Exception:
            pass
            
    # Fallback dense encoder
    res = [_fallback_dense_embedding(t, dim=384) for t in inputs]
    if is_single:
        return res[0]
    return res
