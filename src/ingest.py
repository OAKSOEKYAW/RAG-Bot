import os
import json
import logging
import hashlib
import chromadb
from pathlib import Path
from chromadb.utils import embedding_functions
from docx import Document
from openpyxl import load_workbook
from config import (
    NOTES_DIR, CHROMA_DIR, TRACKER_FILE,
    EMBED_MODEL, CHUNK_SIZE, CHUNK_OVERLAP, SUPPORTED_EXTS
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# ── ChromaDB Setup ────────────────────────────────────────────────
client = chromadb.PersistentClient(path=CHROMA_DIR)
embed_fn = embedding_functions.SentenceTransformerEmbeddingFunction(
    model_name=EMBED_MODEL
)
collection = client.get_or_create_collection(
    name="notes",
    embedding_function=embed_fn,
    metadata={"hnsw:space": "cosine"}
)

# ── Index Tracker ─────────────────────────────────────────────────
# Stores: { "filename.txt": { "hash": "abc123", "chunks": 5 } }
def load_tracker():
    if TRACKER_FILE.exists():
        with open(TRACKER_FILE, "r") as f:
            return json.load(f)
    return {}

def save_tracker(tracker):
    with open(TRACKER_FILE, "w") as f:
        json.dump(tracker, f, indent=2)

def file_hash(path):
    """MD5 hash of file content — detects if file changed."""
    h = hashlib.md5()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()

# ── File Readers ──────────────────────────────────────────────────
def read_txt(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def read_md(path):
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read()

def read_docx(path):
    doc = Document(path)
    return "\n".join([p.text for p in doc.paragraphs if p.text.strip()])

def read_xlsx(path):
    wb = load_workbook(path, read_only=True, data_only=True)
    parts = []
    for sheet in wb.worksheets:
        parts.append(f"[Sheet: {sheet.title}]")
        for row in sheet.iter_rows(values_only=True):
            row_text = " | ".join([str(c) for c in row if c is not None])
            if row_text.strip():
                parts.append(row_text)
    return "\n".join(parts)

def read_file(path):
    ext = Path(path).suffix.lower()
    readers = {
        ".txt":  read_txt,
        ".md":   read_md,
        ".docx": read_docx,
        ".xlsx": read_xlsx,
    }
    try:
        return readers[ext](path)
    except Exception as e:
        logger.error(f"Failed to read {path}: {e}")
        return None

# ── Chunker ───────────────────────────────────────────────────────
def chunk_text(text, source, topic):
    chunks = []
    start = 0
    while start < len(text):
        end = start + CHUNK_SIZE
        chunk = text[start:end].strip()
        if chunk:
            chunks.append({
                "text": chunk,
                "source": source,
                "topic": topic
            })
        start += CHUNK_SIZE - CHUNK_OVERLAP
    return chunks

# ── Index Single File ─────────────────────────────────────────────
def index_file(path, force=False):
    path = Path(path)
    filename = path.name
    topic = path.stem.lower()
    tracker = load_tracker()
    current_hash = file_hash(path)

    # Skip if file hasn't changed
    if not force and filename in tracker:
        if tracker[filename]["hash"] == current_hash:
            logger.info(f"Skipped {filename} — no changes")
            return 0

    text = read_file(path)
    if not text:
        return 0

    # Remove old chunks for this file
    existing = collection.get(where={"source": filename})
    if existing["ids"]:
        collection.delete(ids=existing["ids"])
        logger.info(f"Removed {len(existing['ids'])} old chunks for {filename}")

    # Create new chunks
    chunks = chunk_text(text, source=filename, topic=topic)
    if not chunks:
        return 0

    ids, documents, metadatas = [], [], []
    for i, chunk in enumerate(chunks):
        chunk_id = f"{topic}_{i}_{current_hash[:8]}"
        ids.append(chunk_id)
        documents.append(chunk["text"])
        metadatas.append({"source": filename, "topic": topic})

    collection.add(ids=ids, documents=documents, metadatas=metadatas)

    # Update tracker
    tracker[filename] = {"hash": current_hash, "chunks": len(chunks)}
    save_tracker(tracker)

    logger.info(f"Indexed {filename} → {len(chunks)} chunks")
    return len(chunks)

# ── Scan & Index All New/Changed Files ───────────────────────────
def sync_notes():
    """
    Called on bot startup and by watcher.
    Only indexes new or changed files. Fast after first run.
    """
    tracker = load_tracker()
    new_count = 0
    updated_count = 0
    skipped_count = 0

    for fname in os.listdir(NOTES_DIR):
        ext = Path(fname).suffix.lower()
        if ext not in SUPPORTED_EXTS:
            continue

        fpath = NOTES_DIR / fname
        current_hash = file_hash(fpath)

        if fname not in tracker:
            result = index_file(fpath)
            if result > 0:
                new_count += 1
        elif tracker[fname]["hash"] != current_hash:
            result = index_file(fpath)
            if result > 0:
                updated_count += 1
        else:
            skipped_count += 1

    # Detect deleted files — remove from ChromaDB
    tracked_files = set(tracker.keys())
    current_files = {
        f for f in os.listdir(NOTES_DIR)
        if Path(f).suffix.lower() in SUPPORTED_EXTS
    }
    deleted = tracked_files - current_files
    for fname in deleted:
        existing = collection.get(where={"source": fname})
        if existing["ids"]:
            collection.delete(ids=existing["ids"])
        del tracker[fname]
        logger.info(f"Removed deleted file from index: {fname}")

    if deleted:
        save_tracker(tracker)

    logger.info(
        f"Sync complete — New: {new_count}, "
        f"Updated: {updated_count}, Skipped: {skipped_count}, "
        f"Deleted: {len(deleted)}"
    )
    return new_count, updated_count, skipped_count

if __name__ == "__main__":
    sync_notes()