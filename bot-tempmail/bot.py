import os
import re
import html
import uuid
import logging
import asyncio
from typing import Optional
import httpx
import aiosqlite
from telegram import Update, BotCommand
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

logging.basicConfig(level=logging.INFO, format="%(asctime)s │ %(levelname)s │ %(message)s")
logger = logging.getLogger("mrtemp_bot")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
DB_PATH = "/app/data/tempmail.db"
API_BASE = "https://api.mail.tm"

import sqlite3

def init_db_sync():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    with sqlite3.connect(DB_PATH) as conn:
        conn.execute('''CREATE TABLE IF NOT EXISTS users (
            chat_id INTEGER PRIMARY KEY,
            address TEXT,
            password TEXT,
            token TEXT,
            account_id TEXT
        )''')
        conn.execute('''CREATE TABLE IF NOT EXISTS messages (
            msg_id TEXT PRIMARY KEY
        )''')
        conn.commit()

def main():
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set!")
        return
        
    init_db_sync()

    app = ApplicationBuilder().token(BOT_TOKEN).build()
    
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("novo", cmd_novo))
    app.add_handler(CommandHandler("meu_email", cmd_meu_email))
    
    # Run polling job every 15 seconds
    app.job_queue.run_repeating(check_emails, interval=15)
    
    logger.info("🤖 Mr. Temp Bot started!")
    app.run_polling()

# Mail.tm API helpers
async def get_domain(client: Optional[httpx.AsyncClient] = None) -> str:
    async def _fetch(c: httpx.AsyncClient) -> str:
        resp = await c.get(f"{API_BASE}/domains")
        resp.raise_for_status()
        members = resp.json().get("hydra:member", [])
        active = [m["domain"] for m in members if m.get("isActive", True)]
        if not active:
            raise RuntimeError("No active domains available from mail.tm")
        return active[0]

    if client is not None:
        return await _fetch(client)
    async with httpx.AsyncClient(timeout=15.0) as new_client:
        return await _fetch(new_client)

async def create_account() -> tuple[str, str, str, str]:
    password = str(uuid.uuid4())
    async with httpx.AsyncClient(timeout=15.0) as client:
        domain = await get_domain(client)
        address = f"arthas_{uuid.uuid4().hex[:8]}@{domain}"

        resp = await client.post(f"{API_BASE}/accounts", json={"address": address, "password": password})
        resp.raise_for_status()
        acc_id = resp.json()["id"]

        token_resp = await client.post(f"{API_BASE}/token", json={"address": address, "password": password})
        token_resp.raise_for_status()
        token = token_resp.json()["token"]

        return address, password, token, acc_id

async def fetch_messages(token: str) -> list[dict]:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{API_BASE}/messages", headers={"Authorization": f"Bearer {token}"})
        if resp.status_code == 200:
            return resp.json().get("hydra:member", [])
        return []

async def get_message_content(token: str, msg_id: str) -> dict:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{API_BASE}/messages/{msg_id}", headers={"Authorization": f"Bearer {token}"})
        if resp.status_code == 200:
            return resp.json()
        return {}

# Bot Commands
async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await context.bot.set_my_commands([
        BotCommand("novo", "Gerar um novo e-mail temporário"),
        BotCommand("meu_email", "Mostrar seu e-mail atual"),
    ])
    await update.message.reply_text(
        "👋 Bem-vindo ao *Mr. Temp Bot*!\n\n"
        "Use `/novo` para criar uma conta de e-mail temporário.\n"
        "Qualquer mensagem recebida será enviada automaticamente aqui no chat!",
        parse_mode="Markdown"
    )

async def cmd_novo(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    status_msg = await update.message.reply_text("⏳ Gerando um novo e-mail...")
    
    try:
        address, password, token, acc_id = await create_account()
        
        async with aiosqlite.connect(DB_PATH) as db:
            await db.execute(
                "INSERT OR REPLACE INTO users (chat_id, address, password, token, account_id) VALUES (?, ?, ?, ?, ?)",
                (chat_id, address, password, token, acc_id)
            )
            await db.commit()
            
        await status_msg.edit_text(f"✅ E-mail gerado com sucesso!\n\nSeu endereço:\n`{address}`", parse_mode="Markdown")
    except httpx.HTTPStatusError as e:
        logger.error(f"HTTP error creating account ({e.response.status_code}): {e.response.text}")
        await status_msg.edit_text("❌ Falha ao criar e-mail temporário. Tente novamente mais tarde.")
    except Exception as e:
        logger.error(f"Error creating account: {e!r}")
        await status_msg.edit_text("❌ Falha ao criar e-mail temporário. Tente novamente mais tarde.")

async def cmd_meu_email(update: Update, context: ContextTypes.DEFAULT_TYPE):
    chat_id = update.message.chat_id
    
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT address FROM users WHERE chat_id = ?", (chat_id,)) as cursor:
            row = await cursor.fetchone()
            
            if row:
                await update.message.reply_text(f"Seu endereço atual:\n`{row[0]}`", parse_mode="Markdown")
            else:
                await update.message.reply_text("Você ainda não tem um e-mail. Use `/novo` para gerar um.")

def _extract_email_text(content: dict) -> str:
    """Extract plain text from email payload, falling back to stripped HTML."""
    text = content.get("text") or ""
    if not text:
        html_parts = content.get("html") or []
        raw_html = "\n".join(html_parts) if isinstance(html_parts, list) else str(html_parts)
        text = html.unescape(re.sub(r"<[^>]+>", " ", raw_html))
        text = re.sub(r"\s+", " ", text).strip()
    if len(text) > 1000:
        text = text[:1000] + "\n\n[...Mensagem truncada (limite 1000 chars)...]"
    return text or "(Sem conteúdo)"

# Background Worker
async def check_emails(context: ContextTypes.DEFAULT_TYPE):
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT chat_id, token FROM users") as cursor:
                users = await cursor.fetchall()

            for chat_id, token in users:
                try:
                    msgs = await fetch_messages(token)
                except Exception as e:
                    logger.error(f"Error fetching messages for {chat_id}: {e!r}")
                    continue

                for msg in msgs:
                    msg_id = msg.get("id")
                    if not msg_id:
                        continue

                    # Check if already processed
                    async with db.execute("SELECT msg_id FROM messages WHERE msg_id = ?", (msg_id,)) as msg_cursor:
                        if await msg_cursor.fetchone():
                            continue

                    # New message!
                    try:
                        content = await get_message_content(token, msg_id)
                        subject = html.escape(content.get("subject") or "Sem assunto")
                        sender = html.escape(content.get("from", {}).get("address") or "Desconhecido")
                        text = html.escape(_extract_email_text(content))

                        formatted_msg = (
                            f"📧 <b>NOVO E-MAIL RECEBIDO</b>\n\n"
                            f"<b>De:</b> <code>{sender}</code>\n"
                            f"<b>Assunto:</b> {subject}\n"
                            f"━━━━━━━━━━━━━━━━━━━━\n\n"
                            f"{text}"
                        )

                        await context.bot.send_message(chat_id=chat_id, text=formatted_msg, parse_mode="HTML")
                        # Mark as processed
                        await db.execute("INSERT INTO messages (msg_id) VALUES (?)", (msg_id,))
                        await db.commit()
                    except Exception as e:
                        logger.error(f"Failed to process/send message {msg_id} to {chat_id}: {e!r}")

    except Exception as e:
        logger.error(f"Error in background task: {e!r}")

if __name__ == "__main__":
    main()
