import os
import psycopg2
from dotenv import load_dotenv

load_dotenv()  # lit le fichier .env
print("mdp lu :", os.getenv("DB_PASSWORD"))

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