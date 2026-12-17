"""
utils.py
Fonction commune aux scripts d'analyse : la connexion à la base PostgreSQL.
Les identifiants sont lus dans le fichier .env (voir .env.example).
"""

import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def get_engine():
    """Crée et renvoie une connexion SQLAlchemy à la base arbres_paris,
    à partir des variables DB_* du fichier .env."""
    load_dotenv()
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_USER", "postgres"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST", "localhost"),
        port=int(os.getenv("DB_PORT", "5432")),
        database=os.getenv("DB_NAME", "arbres_paris"),
    )
    return create_engine(url)