import logging
import re
import os
from telegram import Update
from telegram.ext import (
    ApplicationBuilder, CommandHandler,
    MessageHandler, ContextTypes, filters
)
from config import TELEGRAM_TOKEN, ALLOWED_USER_ID, NOTES_DIR, SUPPORTED_EXTS
from retriever import retrieve
from llm import ask
from ingest import sync_notes, index_file
from pathlib import Path

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def is_allowed(update: Update) -> bool:
    return update.effective_user.id == ALLOWED_USER_ID

def parse_message(text: str):
    match = re.match(r"[Tt]opic\s*=\s*(\S+)\s+(.*)", text, re.DOTALL)
    if match:
        return match.group(1).lower().strip(), match.group(2).strip()
    return None, text.strip()

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update): return
    await update.message.reply_text(
        "🤖 *NoteBot Online*\n\n"
        "*Query formats:*\n"
        "`Topic=wsl how do I shutdown a distro`\n"
        "`how do I use git rebase` _(searches all notes)_\n\n"
        "*Commands:*\n"
        "/topics — list all topics\n"
        "/sync — sync new or changed notes\n"
        "/status — index status",
        parse_mode="Markdown"
    )

async def sync(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update): return
    await update.message.reply_text("🔄 Syncing notes...")
    new, updated, skipped = sync_notes()
    await update.message.reply_text(
        f"✅ Sync complete\n"
        f"• New: {new}\n"
        f"• Updated: {updated}\n"
        f"• Skipped (unchanged): {skipped}"
    )

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update): return
    files = [f for f in os.listdir(NOTES_DIR)
             if Path(f).suffix.lower() in SUPPORTED_EXTS]
    await update.message.reply_text(
        f"📊 *Index Status*\n"
        f"• Notes files: {len(files)}\n"
        f"• Notes folder: `{NOTES_DIR}`",
        parse_mode="Markdown"
    )

async def topics(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update): return
    files = [Path(f).stem for f in os.listdir(NOTES_DIR)
             if Path(f).suffix.lower() in SUPPORTED_EXTS]
    files.sort()
    if not files:
        await update.message.reply_text("No notes found yet.")
        return
    topic_list = "\n".join(f"• `{t}`" for t in files)
    await update.message.reply_text(
        f"📚 *Available Topics:*\n{topic_list}",
        parse_mode="Markdown"
    )

async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update): return
    topic, query = parse_message(update.message.text)
    await update.message.reply_text("🔍 Searching...")
    chunks = retrieve(query, topic=topic)
    answer = ask(query, chunks)
    if len(answer) > 4000:
        for i in range(0, len(answer), 4000):
            await update.message.reply_text(answer[i:i+4000])
    else:
        await update.message.reply_text(answer)

if __name__ == "__main__":
    # Sync on startup — only indexes new/changed files
    logger.info("Running startup sync...")
    sync_notes()

    app = ApplicationBuilder().token(TELEGRAM_TOKEN).build()
    app.add_handler(CommandHandler("start",  start))
    app.add_handler(CommandHandler("sync",   sync))
    app.add_handler(CommandHandler("status", status))
    app.add_handler(CommandHandler("topics", topics))
    app.add_handler(MessageHandler(
        filters.TEXT & ~filters.COMMAND, handle_message
    ))
    logger.info("Bot started")
    app.run_polling()