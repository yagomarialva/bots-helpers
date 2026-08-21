import os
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
API_BASE = "https://api.mail.gw"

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

# Mail.gw API helpers
async def get_domain() -> str:
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(f"{API_BASE}/domains")
        resp.raise_for_status()
        data = resp.json()
        return data["hydra:member"][0]["domain"]

async def create_account() -> tuple[str, str, str, str]:
    domain = await get_domain()
    password = str(uuid.uuid4())
    address = f"arthas_{uuid.uuid4().hex[:8]}@{domain}"
    
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.post(f"{API_BASE}/accounts", json={"address": address, "password": password})
        resp.raise_for_status()
        acc_data = resp.json()
        acc_id = acc_data["id"]
        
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
    except Exception as e:
        logger.error(f"Error creating account: {e}")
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

# Background Worker
async def check_emails(context: ContextTypes.DEFAULT_TYPE):
    try:
        async with aiosqlite.connect(DB_PATH) as db:
            async with db.execute("SELECT chat_id, token FROM users") as cursor:
                users = await cursor.fetchall()
                
            for chat_id, token in users:
                msgs = await fetch_messages(token)
                for msg in msgs:
                    msg_id = msg.get("id")
                    
                    # Check if already processed
                    async with db.execute("SELECT msg_id FROM messages WHERE msg_id = ?", (msg_id,)) as msg_cursor:
                        if await msg_cursor.fetchone():
                            continue
                    
                    # New message!
                    content = await get_message_content(token, msg_id)
                    subject = content.get("subject", "Sem assunto")
                    sender = content.get("from", {}).get("address", "Desconhecido")
                    text = content.get("text", "")
                    
                    if len(text) > 1000:
                        text = text[:1000] + "\n\n[...Mensagem truncada (limite 1000 chars)...]"
                        
                    formatted_msg = (
                        f"📧 *NOVO E-MAIL RECEBIDO*\n\n"
                        f"*De:* `{sender}`\n"
                        f"*Assunto:* {subject}\n"
                        f"━━━━━━━━━━━━━━━━━━━━\n\n"
                        f"{text}"
                    )
                    
                    try:
                        await context.bot.send_message(chat_id=chat_id, text=formatted_msg, parse_mode="Markdown")
                        # Mark as processed
                        await db.execute("INSERT INTO messages (msg_id) VALUES (?)", (msg_id,))
                        await db.commit()
                    except Exception as e:
                        logger.error(f"Failed to send message to {chat_id}: {e}")
                        
    except Exception as e:
        logger.error(f"Error in background task: {e}")

if __name__ == "__main__":
    main()
