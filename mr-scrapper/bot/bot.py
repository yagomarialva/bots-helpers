"""
Mr. Scrapper — Telegram Bot
Commands: /start, /buscar, /status, /videos
"""

import logging
import os
import httpx
from pathlib import Path

from telegram import Update, BotCommand, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-8s │ %(name)s │ %(message)s",
)
logger = logging.getLogger("mr_scrapper_bot")

BACKEND_URL = os.getenv("BACKEND_URL", "http://backend:8000")
BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
MEDIA_PATH = os.getenv("MEDIA_PATH", "/app/media")

AUTH_TOKEN: str | None = None


async def _ensure_login():
    """Lazily authenticate as the default user to get a JWT token."""
    global AUTH_TOKEN
    if AUTH_TOKEN:
        return

    logger.info("Auto-authenticating with default credentials...")
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=30.0) as client:
        resp = await client.post(
            "/api/auth/login", json={"email": "teste@email.com", "password": "admin"}
        )
        if resp.status_code == 200:
            AUTH_TOKEN = resp.json().get("access_token")
            logger.info("Auto-authentication successful.")
        else:
            logger.error(f"Auto-authentication failed: {resp.text}")


async def _api_post(path: str, json_data: dict | None = None) -> dict:
    """POST request to backend API."""
    await _ensure_login()
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"} if AUTH_TOKEN else {}
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=30.0) as client:
        resp = await client.post(path, json=json_data, headers=headers)
        resp.raise_for_status()
        return resp.json()


async def _api_get(path: str) -> dict:
    """GET request to backend API."""
    await _ensure_login()
    headers = {"Authorization": f"Bearer {AUTH_TOKEN}"} if AUTH_TOKEN else {}
    async with httpx.AsyncClient(base_url=BACKEND_URL, timeout=30.0) as client:
        resp = await client.get(path, headers=headers)
        resp.raise_for_status()
        return resp.json()


# ─────────────────────────────────────────────────────────────────
# /start
# ─────────────────────────────────────────────────────────────────

async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Welcome message."""
    await context.bot.set_my_commands([
        BotCommand("start", "Iniciar bot"),
        BotCommand("buscar", "Buscar e baixar novos vídeos"),
        BotCommand("status", "Ver status do scraping"),
        BotCommand("videos", "Listar últimos vídeos baixados"),
    ])

    await update.message.reply_text(
        "🎬 *Mr\\. Scrapper Bot*\n\n"
        "Comandos disponíveis:\n"
        "• `/buscar <termo> <quantidade>` — Iniciar scraping\n"
        "• `/status` — Ver progresso atual\n"
        "• `/videos` — Listar os últimos vídeos baixados\n\n"
        "Exemplo: `/buscar nature 10`",
        parse_mode="MarkdownV2",
    )


# ─────────────────────────────────────────────────────────────────
# /buscar <term> <count>
# ─────────────────────────────────────────────────────────────────

async def cmd_buscar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Start a scraping task."""
    if len(context.args) < 2:
        await update.message.reply_text("Uso: /buscar <termo> <quantidade>\nExemplo: /buscar nature 10")
        return

    query = " ".join(context.args[:-1])
    try:
        target_count = int(context.args[-1])
    except ValueError:
        await update.message.reply_text("❌ A quantidade deve ser um número inteiro.")
        return

    try:
        data = await _api_post(
            "/api/scraper/start",
            {"query": query, "target_count": target_count},
        )
        await update.message.reply_text(
            f"🚀 Scraping iniciado!\n\n"
            f"🔍 Busca: *{query}*\n"
            f"🎯 Meta: *{target_count}* vídeos\n\n"
            f"Use /status para acompanhar o progresso.",
            parse_mode="Markdown",
        )
    except httpx.HTTPStatusError as e:
        detail = e.response.json().get("detail", "Erro desconhecido")
        await update.message.reply_text(f"❌ Erro: {detail}")
    except Exception as e:
        await update.message.reply_text(f"❌ Erro ao iniciar scraping: {e}")


# ─────────────────────────────────────────────────────────────────
# /status
# ─────────────────────────────────────────────────────────────────

async def cmd_status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Check scraping task status."""
    try:
        data = await _api_get("/api/scraper/status")

        if not data.get("is_running"):
            await update.message.reply_text("💤 Nenhuma tarefa de scraping em execução.")
            return

        progress = data.get("progress_percent", 0)
        bar_filled = int(progress / 5)
        bar = "█" * bar_filled + "░" * (20 - bar_filled)

        msg = (
            f"📊 *Status do Scraping*\n\n"
            f"🔍 Busca: `{data.get('query', '—')}`\n"
            f"🎯 Meta: {data.get('target_count', 0)}\n"
            f"✅ Baixados: {data.get('downloaded_count', 0)}\n"
            f"❌ Falhas: {data.get('failed_count', 0)}\n\n"
            f"`[{bar}] {progress:.1f}%`"
        )
        await update.message.reply_text(msg, parse_mode="Markdown")

    except Exception as e:
        await update.message.reply_text(f"❌ Erro ao consultar status: {e}")


# ─────────────────────────────────────────────────────────────────
# /videos
# ─────────────────────────────────────────────────────────────────

async def cmd_videos(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """List the last 5 downloaded videos."""
    try:
        data = await _api_get("/api/videos?page=1&page_size=5")
        items = data.get("items", [])
        
        if not items:
            await update.message.reply_text("📭 Nenhum vídeo encontrado.")
            return
            
        await update.message.reply_text("🎬 *Últimos 5 vídeos baixados:*", parse_mode="Markdown")
        
        for video in items:
            title = video.get("title", "Sem título")
            vid_id = video.get("id")
            thumb_path = video.get("thumb_path")
            platform = video.get("platform", "Desconhecida")
            
            keyboard = [[InlineKeyboardButton("📥 Receber Vídeo", callback_data=f"dl_{vid_id}")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            caption = f"📺 *{title}*\nOrigem: {platform}"
            
            photo_sent = False
            if thumb_path:
                full_thumb_path = Path(MEDIA_PATH) / thumb_path
                if full_thumb_path.exists():
                    with open(full_thumb_path, "rb") as f:
                        await context.bot.send_photo(
                            chat_id=update.message.chat_id,
                            photo=f,
                            caption=caption,
                            reply_markup=reply_markup,
                            parse_mode="Markdown"
                        )
                    photo_sent = True
            
            if not photo_sent:
                await update.message.reply_text(
                    caption, 
                    reply_markup=reply_markup,
                    parse_mode="Markdown"
                )

    except Exception as e:
        await update.message.reply_text(f"❌ Erro ao buscar vídeos: {e}")


# ─────────────────────────────────────────────────────────────────
# Callback Handler (Download video)
# ─────────────────────────────────────────────────────────────────

async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle inline button clicks."""
    query = update.callback_query
    await query.answer()

    data = query.data
    if data.startswith("dl_"):
        video_id = data[3:]
        
        await query.edit_message_reply_markup(reply_markup=None)
        status_msg = await query.message.reply_text("⏳ Preparando o vídeo para envio...")
        
        try:
            video_data = await _api_get(f"/api/videos/{video_id}")
            video_path = video_data.get("video_path")
            title = video_data.get("title", "video")
            
            if not video_path:
                await status_msg.edit_text("❌ Erro: Caminho do vídeo não encontrado no banco de dados.")
                return
                
            full_path = Path(MEDIA_PATH) / video_path
            
            if not full_path.exists():
                await status_msg.edit_text("❌ Erro: Arquivo físico não encontrado no HD do servidor.")
                return
                
            await status_msg.edit_text("📤 Fazendo upload para o Telegram...")
            
            # Send the video file
            with open(full_path, "rb") as f:
                await context.bot.send_video(
                    chat_id=query.message.chat_id,
                    video=f,
                    caption=f"🎬 {title}",
                    supports_streaming=True
                )
                
            await status_msg.delete()
            
        except Exception as e:
            logger.error(f"Download error: {e}")
            await status_msg.edit_text(f"❌ Erro ao enviar vídeo: {e}")


# ─────────────────────────────────────────────────────────────────
# Main
# ─────────────────────────────────────────────────────────────────

def main():
    if not BOT_TOKEN:
        logger.error("TELEGRAM_BOT_TOKEN not set. Exiting.")
        return

    logger.info("🤖 Starting Mr. Scrapper Telegram Bot...")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("buscar", cmd_buscar))
    app.add_handler(CommandHandler("status", cmd_status))
    app.add_handler(CommandHandler("videos", cmd_videos))
    app.add_handler(CallbackQueryHandler(handle_callback))

    app.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
