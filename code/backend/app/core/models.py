# GlassBoxAi/backend/app/core/models.py

from sentence_transformers import SentenceTransformer

# Load model once (Global) to avoid high memory usage and reloading
# This instance is imported by other services
model = SentenceTransformer('all-MiniLM-L6-v2')