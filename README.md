# RAG-Bot — Personal Knowledge Base Telegram Bot

A Telegram bot that answers your questions based on your own notes.
You ask, it searches your files, and replies with an answer — no generic AI responses, only what's in your notes.

---

## Table of Contents

1. [Objective](#objective)
2. [Design](#design)
3. [Implementation](#implementation)
4. [Migration Guide](#migration-guide)
5. [Security](#security)

---

## Objective

The goal of this project is to build a personal Telegram bot that acts as a smart search engine over your own notes. Instead of scrolling through files trying to find something you wrote down, you just ask the bot and it finds the answer for you.

The bot supports notes in `.txt`, `.md`, `.docx`, and `.xlsx` formats. As you add more notes over time, the bot automatically picks them up the next time it syncs. The project is designed to be portable — you can run it on Windows WSL, a Raspberry Pi, or any Linux machine by copying one folder.

---

## Design

### How It Works (The Big Picture)

```
You drop notes into the notes/ folder
            ↓
ingest.py reads, chunks, and indexes them into ChromaDB
            ↓
You send a message to your Telegram bot
            ↓
retriever.py searches ChromaDB for relevant chunks
            ↓
Top results are sent to Groq API (LLM)
            ↓
Groq returns a clean answer based only on your notes
            ↓
The answer appears in Telegram
```

### Architecture

| Component | Role |
|---|---|
| Telegram Bot | The interface — how you talk to the bot |
| ChromaDB | Local vector database — stores your notes as searchable embeddings |
| Sentence Transformers | Converts text into vectors (numbers) so similarity search works |
| BM25 | Keyword-based search — combined with vector search for better accuracy |
| Groq API | The LLM engine — reads retrieved chunks and generates a clean answer |

### Query Formats

You can query the bot in two ways:

```
Topic=wsl how do I shutdown a distro       ← searches only wsl notes
how do I shutdown a wsl distro             ← searches all notes
```

The `Topic=` prefix narrows the search to a specific file, which is faster and more precise when you know which note has the answer.

### Project Structure

```
RAG-Bot/
├── notes/                  ← Drop your note files here
├── data/
│   ├── chromadb/           ← Vector database (auto-created)
│   └── index_tracker.json  ← Tracks which files are indexed
├── logs/
│   └── bot.log
├── src/
│   ├── config.py           ← All settings and paths
│   ├── ingest.py           ← Reads and indexes your notes
│   ├── retriever.py        ← Searches the vector database
│   ├── llm.py              ← Calls Groq API
│   └── bot.py              ← Telegram bot (main entry point)
├── .env                    ← Your API keys (never share this)
├── requirements.txt        ← All Python packages
└── run.sh                  ← Start the bot with one command
```

---

## Implementation

### Tools and Services Used

| Tool | Purpose |
|---|---|
| Python 3.10+ | Programming language |
| Telegram BotFather | Creates your Telegram bot and gives you the token |
| Groq API | Free, fast LLM API — runs llama3 on their servers |
| ChromaDB | Local vector database — no external service needed |

### Packages Installed

These are installed inside the virtual environment (`venv/`) using `pip install`.

| Package | Why It's Needed |
|---|---|
| `python-telegram-bot` | Connects your Python code to Telegram's API |
| `chromadb` | The local vector database that stores indexed notes |
| `sentence-transformers` | Downloads and runs the embedding model (`all-MiniLM-L6-v2`) that converts text to vectors |
| `groq` | Python client for calling the Groq API |
| `python-docx` | Reads `.docx` Word files |
| `openpyxl` | Reads `.xlsx` Excel files |
| `python-dotenv` | Reads your `.env` file so API keys don't have to be hardcoded |
| `watchdog` | Watches the notes folder for new or changed files |
| `rank-bm25` | Keyword-based search algorithm used alongside vector search |

### What is a Virtual Environment?

A virtual environment (`venv/`) is an isolated Python installation just for this project. It keeps all the packages above separate from your system Python so they don't conflict with other projects.

To activate it: `source venv/bin/activate`
To deactivate: `deactivate`

The `(venv)` prefix in your terminal means it is active.

### Python Files Explained

#### `config.py`
Loads all settings from `.env` and defines all paths. All paths are **relative to the project root** using Python's `pathlib` — this is what makes the project portable across machines.

#### `ingest.py`
Reads your note files, splits them into chunks of ~500 characters, converts them to vectors using `sentence-transformers`, and stores them in ChromaDB. It also maintains `index_tracker.json` which records the MD5 hash of each file. On the next sync, only files whose hash has changed get re-indexed — so syncing is fast even with hundreds of notes.

Supported formats: `.txt` `.md` `.docx` `.xlsx`

> OneNote `.one` files are not supported. Export them to `.docx` or `.md` from OneNote before dropping them in the notes folder.

#### `retriever.py`
Takes your query, converts it to a vector, and searches ChromaDB for the most similar chunks. It then re-ranks the results using BM25 keyword scoring combined with the semantic similarity score (60% semantic, 40% keyword). This hybrid approach gives better results than either method alone.

#### `llm.py`
Takes the retrieved chunks and your original question, builds a prompt, and sends it to the Groq API. The system prompt instructs the model to answer **only from the provided notes** and to mention which file the answer came from. Temperature is set to `0.1` (near zero) to keep answers factual and close to what is actually in your notes.

#### `bot.py`
The main entry point. Runs a sync on startup (indexes any new notes), then starts polling Telegram for messages. Handles these commands:

| Command | What it does |
|---|---|
| `/start` | Shows usage instructions |
| `/topics` | Lists all available note files |
| `/sync` | Manually re-indexes new or changed notes |
| `/status` | Shows how many note files are in the folder |

### The `.env` File

```env
TELEGRAM_TOKEN=your_telegram_bot_token
GROQ_API_KEY=your_groq_api_key
ALLOWED_USER_ID=your_telegram_numeric_id
```

- **TELEGRAM_TOKEN** — Get from @BotFather on Telegram
- **GROQ_API_KEY** — Get from console.groq.com (free account)
- **ALLOWED_USER_ID** — Your personal Telegram numeric ID. Get it by messaging @userinfobot on Telegram. This ensures only you can use the bot.

### Running the Bot

```bash
# First time setup
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Start the bot
./run.sh
```

`run.sh` activates the venv and runs `bot.py` automatically.

---

## Migration Guide

When you want to move the bot to another machine (e.g. Raspberry Pi), follow these steps.

### What to Copy

Copy the **entire RAG-Bot folder**. Everything travels with it:

- Your notes
- The ChromaDB database (already indexed — no re-indexing needed)
- All source code
- `requirements.txt`
- `.env` file

### What NOT to Copy

Do **not** copy the `venv/` folder. Virtual environments have hardcoded paths baked into them and will not work on a different machine. You need to recreate it on the new machine.

### Steps on the New Machine

```bash
# 1. Install Python (if not already installed)
sudo apt update && sudo apt install -y python3 python3-pip python3-venv

# 2. Navigate to the project folder
cd RAG-Bot

# 3. Recreate the virtual environment
python3 -m venv venv
source venv/bin/activate

# 4. Install all packages
pip install -r requirements.txt

# 5. Run the bot
./run.sh
```

### Raspberry Pi Note

The Raspberry Pi uses ARM architecture (not x86 like a regular PC). Most packages install fine, but if `pip install -r requirements.txt` fails on the Pi, run this instead and let pip figure out the correct ARM versions:

```bash
pip install --upgrade python-telegram-bot chromadb sentence-transformers groq python-docx openpyxl python-dotenv watchdog rank-bm25
```

Then save the new versions:

```bash
pip freeze > requirements.txt
```

---

## Security

### Do's

- **Restrict `.env` file permissions** so only your user can read it:
  ```bash
  chmod 600 .env
  ```

- **Add a `.gitignore`** before pushing to GitHub so your secrets never get uploaded:
  ```
  .env
  venv/
  data/
  logs/
  ```

- **Set a usage limit on Groq** — log into console.groq.com and set a monthly token cap to prevent unexpected quota usage if your key ever leaks.

- **Keep `ALLOWED_USER_ID` set** in `.env`. This is your main protection — the bot will silently ignore any message from anyone who is not you.

- **Suppress token from logs** — add this line near the top of `bot.py` after the imports to stop your Telegram token from appearing in terminal output:
  ```python
  logging.getLogger("httpx").setLevel(logging.WARNING)
  ```

### Don'ts

- **Never commit `.env` to GitHub.** Your Telegram token and Groq API key are in there. Anyone who gets them can control your bot and burn through your API quota.

- **Never put sensitive information in your notes** — passwords, private keys, personal credentials, banking info. The bot retrieves content directly from your notes and sends it to Telegram. What goes in the notes can come out through the bot.

- **Never remove the `ALLOWED_USER_ID` check** from `bot.py`. Without it, anyone who finds your bot username on Telegram can query your personal notes.

- **Never share your Groq API key.** It is tied to your account and has a usage quota.

### What You Don't Need to Worry About

- No ports are open on your machine. The bot uses **outbound polling** to Telegram — it reaches out to Telegram's servers, nothing reaches in.
- ChromaDB runs **fully locally** — your notes never leave your machine except for the chunks sent to Groq for answering queries.
- There is no web server, no exposed endpoints, nothing listening for incoming connections.

---

*Built on WSL Kali Linux, designed to migrate to Raspberry Pi.*
