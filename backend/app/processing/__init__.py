# backend/app/processing/__init__.py
from .preprocess import clean_image
from .deruling import remove_ruling

__all__ = ["clean_image", "remove_ruling"]
