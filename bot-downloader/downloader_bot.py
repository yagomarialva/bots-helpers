import os
import telebot
import yt_dlp
import subprocess
import logging

# Configurações iniciais capturadas via Gitea Secrets/Docker
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = int(os.getenv("CHAT_ID", "0"))
NEXTCLOUD_DIR = "/app/nextcloud_data" 

bot = telebot.TeleBot(TOKEN)

# --- FUNÇÃO DE SCAN ---
def run_nextcloud_scan(message=None):
    try:
        # Pega as variaveis do env
        nextcloud_container = os.getenv("NEXTCLOUD_CONTAINER", "nextcloud-app-1")
        nextcloud_user_path = os.getenv("NEXTCLOUD_USER_PATH", "yagobentes/files/Downloads_Bot_Downloader")
        
        subprocess.run([
            "docker", "exec", "-u", "www-data", nextcloud_container, 
            "php", "occ", "files:scan", "--path", nextcloud_user_path
        ], check=True)
        return True
    except Exception as e:
        print(f"⚠️ Erro no scan: {e}")
        return False

# --- MOTOR DE DOWNLOAD BLINDADO ---
def download_video(url):
    """Motor de download via yt-dlp"""
    
    url = url.replace("https://x.com", "https://twitter.com")
    
    ydl_opts = {
        'format': 'best[ext=mp4]/best',
        'outtmpl': f'{NEXTCLOUD_DIR}/%(title)s.%(ext)s',
        'max_filesize': 150 * 1024 * 1024,
        'cookiefile': 'cookies.txt' 
    }
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        return ydl.prepare_filename(info)

# --- COMANDO DE HELP / START ---
@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    if message.chat.id != CHAT_ID:
        bot.reply_to(message, "🚫 Acesso restrito ao administrador.")
        return

    help_text = (
        "🤖 **Yago Downloader Bot v2.3**\n\n"
        "Comandos disponíveis:\n"
        "🚀 `/download [link]` - Baixa mídia do Instagram, TikTok ou Twitter.\n"
        "ℹ️ `/help` - Mostra este menu de ajuda.\n\n"
        "**Notas Técnicas:**\n"
        "• Arquivos salvos direto no HD de Backup.\n"
        "• Limite de envio no Telegram: 50MB."
    )
    bot.reply_to(message, help_text, parse_mode="Markdown")

# --- COMANDO DE DOWNLOAD ---
@bot.message_handler(commands=['download'])
def handle_download(message):
    if message.chat.id != CHAT_ID: return

    comando = message.text.split()
    if len(comando) < 2:
        bot.reply_to(message, "❓ Uso: `/download [link]`")
        return
    
    url = comando[1]
    status_msg = bot.reply_to(message, "🚀 Iniciando processamento...")
    
    try:
        # 1. Download
        file_path = download_video(url)
        file_name = os.path.basename(file_path)

        # 2. Status
        bot.edit_message_text("📂 Download OK!\nEnviando...", 
                             message.chat.id, status_msg.message_id)
        
        # 3. Entrega
        file_size = os.path.getsize(file_path)
        if file_size <= 50 * 1024 * 1024:
            with open(file_path, 'rb') as video:
                bot.send_video(message.chat.id, video, 
                             caption=f"✅ Sucesso!\n🎥 {file_name}")
        else:
            bot.send_message(message.chat.id, f"✅ Salvo no HD de Backup!\nO arquivo é grande ({file_size/1024/1024:.1f}MB), então não pode ser enviado pelo Telegram.")
        
        bot.delete_message(message.chat.id, status_msg.message_id)
        
    except Exception as e:
        bot.edit_message_text(f"❌ Erro:\n{str(e)[:200]}", 
                             message.chat.id, status_msg.message_id)

from telebot.types import BotCommand

bot.set_my_commands([
    BotCommand("download", "Baixar vídeos do Instagram/TikTok/Twitter"),
    BotCommand("help", "Menu de Ajuda")
])

print("🚀 Bot iniciado com Help, Fix do X.com, Correção do Nextcloud e Comandos de Menu!")
bot.infinity_polling()