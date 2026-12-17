"""
test_connexion.py
Petit script à lancer en premier, pour vérifier que la connexion à
PostgreSQL fonctionne avec les identifiants du fichier .env.
Affiche la version de PostgreSQL si tout va bien.

Lancement : py scripts/test_connexion.py
"""

import os

import psycopg2
from dotenv import load_dotenv


def main():
    """Se connecte à la base avec les variables DB_* du fichier .env,
    affiche la version de PostgreSQL, puis ferme la connexion."""
    load_dotenv()
    conn = psycopg2.connect(
        dbname=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
    )
    cur = conn.cursor()
    cur.execute("SELECT version();")
    print(cur.fetchone())
    conn.close()


# Lance main() seulement si on exécute ce fichier directement (pas s'il est importé)
if __name__ == "__main__":
    main()
