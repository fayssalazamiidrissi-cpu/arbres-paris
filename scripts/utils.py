"""utils.py : connexion à la base PostgreSQL.

Les identifiants sont lus dans un fichier .env (jamais dans le code, jamais sur Git) :

    PGHOST=localhost
    PGPORT=5432
    PGDATABASE=arbres_paris
    PGUSER=postgres
    PGPASSWORD=mon_mot_de_passe
"""
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import URL


def get_engine():
    """Retourne un moteur SQLAlchemy connecté à la base arbres_paris."""
    load_dotenv()
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("PGUSER", "postgres"),
        password=os.getenv("PGPASSWORD"),
        host=os.getenv("PGHOST", "localhost"),
        port=int(os.getenv("PGPORT", "5432")),
        database=os.getenv("PGDATABASE", "arbres_paris"),
    )
    return create_engine(url)
