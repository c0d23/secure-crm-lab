"""Run with python -m app.main (local SQLite), or use docker compose."""
import os
from urllib.parse import quote
import uvicorn
from app.lab import create_app

def from_environment():
    password = os.environ["LAB_DEMO_PASSWORD"]
    if os.getenv("LAB_PG_HOST"):
        pg_password = quote(os.environ["LAB_PG_PASSWORD"],safe="")
        db = f"postgresql://lab:{pg_password}@{os.environ['LAB_PG_HOST']}:5432/secure_crm_lab"
    else:
        db = os.getenv("LAB_DB_PATH","lab.db")
    return create_app(db,password)

def main():
    uvicorn.run(from_environment(), host="127.0.0.1", port=8000, log_level="info")

if __name__=="__main__":
    main()
