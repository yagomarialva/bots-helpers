import os
import telebot
import psutil
import docker

class SentinelaBot:
    def __init__(self):
        # Configurações de Autenticação
        self.token = os.getenv("TELEGRAM_TOKEN")
        self.chat_id = int(os.getenv("CHAT_ID", "0"))
        self.bot = telebot.TeleBot(self.token)
        
        # Cliente Docker
        try:
            self.docker_client = docker.from_env()
        except Exception as e:
            print(f"❌ Erro ao conectar ao Docker: {e}")
        
        self.setup_handlers()

    def is_authorized(self, cid):
        return cid == self.chat_id

    def setup_handlers(self):
        # --- INFRAESTRUTURA E HARDWARE ---
        @self.bot.message_handler(commands=['status'])
        def handle_status(m):
            if not self.is_authorized(m.chat.id): return
            
            cpu = psutil.cpu_percent()
            ram = psutil.virtual_memory().percent
            
            # Disco do Sistema (Raiz do servidor mapeada)
            try:
                host_root = os.getenv("HOST_ROOT_DIR", "/host_root")
                disk_sys = psutil.disk_usage(host_root).percent
            except:
                disk_sys = psutil.disk_usage('/').percent
            
            # Disco Secundário (HD Interno)
            try:
                host_bkp = os.getenv("HOST_BKP_DIR", "/mnt/hd_interno")
                disk_bkp = psutil.disk_usage(host_bkp).percent
                disk_bkp_str = f"{disk_bkp}%"
            except:
                disk_bkp_str = "OFF ❌"
                
            # Disco Terciário (HD Externo/Media)
            try:
                host_media = os.getenv("HOST_MEDIA_DIR", "/mnt/hd_externo")
                disk_media = psutil.disk_usage(host_media).percent
                disk_media_str = f"{disk_media}%"
            except:
                disk_media_str = "OFF ❌"

            temp_val = "N/A"
            try:
                sensors = psutil.sensors_temperatures()
                if sensors:
                    for name, entries in sensors.items():
                        if entries:
                            temp_val = f"{entries[0].current}°C"
                            break
            except:
                temp_val = "N/A"
            
            msg = (f"🖥️ <b>Seismitoad: Status do Servidor</b>\n"
                   f"🌡️ Temp: {temp_val}\n"
                   f"⚙️ CPU: {cpu}%\n"
                   f"🧠 RAM: {ram}%\n"
                   f"💿 Sistema (SSD): {disk_sys}%\n"
                   f"📦 HD Interno: {disk_bkp_str}\n"
                   f"🎬 HD Externo (Mídia/Nextcloud): {disk_media_str}")
            
            # Alterado para HTML para evitar crash de formatação no Telegram
            self.bot.reply_to(m, msg, parse_mode="HTML")

        # --- GERENCIAMENTO DOCKER ---
        @self.bot.message_handler(commands=['docker_list'])
        def handle_docker_list(m):
            if not self.is_authorized(m.chat.id): return
            try:
                containers = self.docker_client.containers.list(all=True)
                msg = "🐳 <b>Containers Docker:</b>\n"
                for c in containers:
                    status = "✅" if c.status == "running" else "🛑"
                    msg += f"{status} <code>{c.name}</code>\n"
                self.bot.reply_to(m, msg, parse_mode="HTML")
            except Exception as e:
                self.bot.reply_to(m, f"❌ Erro Docker: {str(e)}")

        @self.bot.message_handler(commands=['docker_restart'])
        def handle_docker_restart(m):
            if not self.is_authorized(m.chat.id): return
            try:
                parts = m.text.split()
                if len(parts) < 2:
                    return self.bot.reply_to(m, "⚠️ Use: <code>/docker_restart nome_do_container</code>", parse_mode="HTML")
                
                name = parts[1]
                container = self.docker_client.containers.get(name)
                container.restart()
                
                self.bot.reply_to(m, f"⚙️ Container <code>{name}</code> reiniciado com sucesso.", parse_mode="HTML")
            except Exception as e:
                self.bot.reply_to(m, f"❌ Erro ao reiniciar: {str(e)}")

        # --- A INTEGRAÇÃO DO BACKUP RESTAURADA ---
        @self.bot.message_handler(commands=['backup_log'])
        def handle_backup_log(m):
            if not self.is_authorized(m.chat.id): return
            try:
                # Lê as últimas 15 linhas do log real do seu script de infraestrutura
                log_file = os.getenv("HOST_LOG_FILE", "/app/logs/backup_geral.log")
                with open(log_file, 'r') as f:
                    linhas = f.readlines()[-15:]
                    texto_log = "".join(linhas)
                
                msg = f"📄 <b>Últimas ações do Backup:</b>\n<pre>{texto_log}</pre>"
                self.bot.reply_to(m, msg, parse_mode="HTML")
            except Exception as e:
                self.bot.reply_to(m, "❌ Arquivo de log não encontrado. O backup já rodou hoje?")

        # --- AJUDA ---
        @self.bot.message_handler(commands=['help', 'ajuda', 'start'])
        def handle_help(m):
            if not self.is_authorized(m.chat.id): return
            msg = (
                "💂‍♂️ <b>Bot Sentinela (O Seismitoad Tricolor) v5.0</b>\n"
                "━━━━━━━━━━━━━━━\n"
                "🖥️ /status - Saúde do Hardware e Discos\n"
                "🐳 /docker_list - Listar todos os containers\n"
                "⚙️ /docker_restart [nome] - Reiniciar um container\n"
                "📄 /backup_log - Ver o log da madrugada do GDrive/iCloud\n"
            )
            self.bot.reply_to(m, msg, parse_mode="HTML")

    def run(self):
        from telebot.types import BotCommand
        self.bot.set_my_commands([
            BotCommand("status", "Saúde do Hardware e Discos"),
            BotCommand("docker_list", "Listar todos os containers"),
            BotCommand("docker_restart", "Reiniciar um container (ex: /docker_restart nome)"),
            BotCommand("backup_log", "Ver o log de backup"),
            BotCommand("help", "Menu de Ajuda")
        ])
        print("🚀 Sentinela (Seismitoad) iniciado e blindado com Comandos de Menu...")
        self.bot.infinity_polling()

if __name__ == "__main__":
    SentinelaBot().run()