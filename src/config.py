import os
from dotenv import load_dotenv
from pathlib import Path

# ── Base directory = wherever this project lives ─────────────────
# Works on WSL (/mnt/d/MyBots/RAG-Bot) and Pi (/home/pi/RAG-Bot)
BASE_DIR = Path(__file__).resolve().parent.parent

load_dotenv(BASE_DIR / ".env")

# ── API Keys ──────────────────────────────────────────────────────
TELEGRAM_TOKEN   = os.getenv("TELEGRAM_TOKEN")
GROQ_API_KEY     = os.getenv("GROQ_API_KEY")
ALLOWED_USER_ID  = int(os.getenv("ALLOWED_USER_ID"))

# ── Paths — all relative to BASE_DIR ─────────────────────────────
NOTES_DIR        = BASE_DIR / "notes"
CHROMA_DIR       = str(BASE_DIR / "data" / "chromadb")
TRACKER_FILE     = BASE_DIR / "data" / "index_tracker.json"
LOG_FILE         = BASE_DIR / "logs" / "bot.log"

# ── Model Settings ────────────────────────────────────────────────
EMBED_MODEL      = "all-MiniLM-L6-v2"
GROQ_MODEL       = "llama-3.1-8b-instant"
CHUNK_SIZE       = 500
CHUNK_OVERLAP    = 50
TOP_K            = 5

# ── Supported file types ──────────────────────────────────────────
SUPPORTED_EXTS   = {".txt", ".md", ".docx", ".xlsx"}