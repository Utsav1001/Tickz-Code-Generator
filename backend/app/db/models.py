from datetime import datetime
from sqlalchemy import Column, Integer, String, Text, DateTime
from pgvector.sqlalchemy import Vector
from .session import Base


class TemplateEmbedding(Base):
    __tablename__ = "template_embeddings"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    template_name = Column(String(128), unique=True, index=True, nullable=False)
    description_text = Column(Text, nullable=False)
    embedding = Column(Vector(384), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

    def __repr__(self):
        return f"<TemplateEmbedding(template_name='{self.template_name}', dim=384)>"
