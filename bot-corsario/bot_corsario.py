import os
import telebot
import qbittorrentapi
import requests
from telebot.types import InlineKeyboardMarkup, InlineKeyboardButton

class CorsarioBot:
    def __init__(self):
        self.token = os.getenv("TELEGRAM_TOKEN")
        self.chat_id = int(os.getenv("CHAT_ID", "0"))
        self.bot = telebot.TeleBot(self.token)
        
        # Cliente qBittorrent
        self.qb = qbittorrentapi.Client(
            host=os.getenv("QBIT_HOST"),
            port=int(os.getenv("QBIT_PORT", "8091")), 
            username=os.getenv("QBIT_USER"),
            password=os.getenv("QBIT_PASS"),
            REQUESTS_ARGS={'timeout': (10, 30)}
        )
        
        self.setup_handlers()

    def is_authorized(self, cid):
        return cid == self.chat_id

    def format_size(self, size):
        if size is None: return "0 B"
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024: return f"{size:.2f} {unit}"
            size /= 1024
        return f"{size:.2f} TB"

    # Função para limpar caracteres que quebram o Telegram
    def limpar_texto(self, texto):
        return texto.replace('_', ' ').replace('*', '').replace('`', "'").replace('[', '(').replace(']', ')')

    def setup_handlers(self):
        # ==========================================
        # 1. O NOVO MOTOR DE BUSCA COM BOTÕES
        # ==========================================
        @self.bot.message_handler(commands=['buscar'])
        def handle_buscar(m):
            if not self.is_authorized(m.chat.id): return
            termo = m.text.replace('/buscar ', '').strip()
            if not termo or termo.startswith('/'):
                return self.bot.reply_to(m, "O que você quer buscar? Use: /buscar [nome do filme/curso]")
            
            msg_status = self.bot.reply_to(m, f"🔎 Vasculhando as profundezas por: {termo}...")
            
            try:
                # Bate na API do Pirate Bay
                resp = requests.get(f"https://apibay.org/q.php?q={termo}", timeout=15)
                data = resp.json()

                # Se voltar vazio ou com ID 0, não achou nada
                if not data or data[0].get('id') == '0':
                    return self.bot.edit_message_text("❌ Nenhum tesouro encontrado com esse nome.", m.chat.id, msg_status.message_id)

                resultados = data[:5] # Pega apenas os 5 melhores resultados
                texto = f"🏴‍☠️ **Top 5 Resultados para '{termo}':**\n\n"
                markup = InlineKeyboardMarkup()

                for i, r in enumerate(resultados):
                    nome = self.limpar_texto(r.get('name', 'Desconhecido')[:60]) # Limita a 60 caracteres
                    tamanho = self.format_size(int(r.get('size', 0)))
                    seeders = r.get('seeders', 0)
                    hash_torrent = r.get('info_hash')

                    texto += f"**{i+1}.** `{nome}`\n📦 {tamanho} | 🌱 {seeders} seeds\n\n"

                    # Cria um botão para cada resultado salvando o Hash do torrent
                    btn = InlineKeyboardButton(f"📥 Baixar Opção {i+1}", callback_data=f"dl|{hash_torrent}")
                    markup.add(btn)

                # Envia a lista com os botões anexados
                self.bot.edit_message_text(texto, m.chat.id, msg_status.message_id, parse_mode="Markdown", reply_markup=markup)
            
            except Exception as e:
                self.bot.edit_message_text(f"❌ Erro na busca: {str(e)[:100]}", m.chat.id, msg_status.message_id)

        # ==========================================
        # 2. O RECEPTOR DOS BOTÕES (Quando você clica)
        # ==========================================
        @self.bot.callback_query_handler(func=lambda call: call.data.startswith('dl|'))
        def handle_callback_download(call):
            if not self.is_authorized(call.message.chat.id): return
            
            # Pega o Hash do botão e monta o Magnet Link universal
            hash_torrent = call.data.split('|')[1]
            magnet = f"magnet:?xt=urn:btih:{hash_torrent}&tr=udp%3A%2F%2Ftracker.opentrackr.org%3A1337%2Fannounce"
            
            try:
                self.qb.auth_log_in()
                self.qb.torrents_add(urls=magnet)
                
                # Avisa que deu certo no balão pop-up e no chat
                self.bot.answer_callback_query(call.id, "🏴‍☠️ Adicionado ao qBittorrent!")
                self.bot.send_message(call.message.chat.id, "✅ Torrent enviado com sucesso! Acompanhe com /downloads")
            except Exception as e:
                self.bot.answer_callback_query(call.id, "❌ Erro ao enviar.")
                self.bot.send_message(call.message.chat.id, f"❌ Erro interno do qBittorrent: {str(e)[:100]}")

        # ==========================================
        # 3. COMANDOS CLÁSSICOS (Mantidos)
        # ==========================================
        @self.bot.message_handler(commands=['baixar'])
        def handle_baixar(m):
            if not self.is_authorized(m.chat.id): return
            magnet = m.text.replace('/baixar ', '').strip()
            if not magnet.startswith('magnet:'):
                return self.bot.reply_to(m, "Link magnet inválido.")
            try:
                self.qb.auth_log_in()
                self.qb.torrents_add(urls=magnet)
                self.bot.reply_to(m, "🏴‍☠️ Adicionado ao navio! O download começou.")
            except Exception as e:
                self.bot.reply_to(m, f"❌ Erro ao baixar: {str(e)[:100]}")

        @self.bot.message_handler(commands=['downloads'])
        def handle_downloads(m):
            if not self.is_authorized(m.chat.id): return
            try:
                self.qb.auth_log_in()
                torrents = self.qb.torrents_info()
                if not torrents:
                    return self.bot.reply_to(m, "✅ Nenhum download ativo.")
                
                msg = "📥 Progresso dos Downloads:\n\n"
                for t in torrents:
                    status = "✅" if t.progress == 1 else "⏳"
                    msg += f"{status} {t.name[:30]}\n📊 {t.progress*100:.1f}% | ⬇️ {self.format_size(t.dlspeed)}/s\n\n"
                self.bot.reply_to(m, msg)
            except Exception as e:
                self.bot.reply_to(m, f"❌ Erro no qBittorrent: {str(e)[:150]}")

        @self.bot.message_handler(commands=['start', 'help'])
        def handle_help(m):
            msg = ("🏴‍☠️ **Bot Corsário v5.0 (Com Busca Inteligente)**\n"
                   "━━━━━━━━━━━━━━━\n"
                   "🔍 `/buscar [nome]` -> Procura e mostra botões para baixar.\n"
                   "📥 `/baixar [magnet]` -> Baixa direto de um link magnet.\n"
                   "📊 `/downloads` -> Mostra o progresso dos torrents.")
            self.bot.reply_to(m, msg, parse_mode="Markdown")

if __name__ == "__main__":
    bot = CorsarioBot()
    from telebot.types import BotCommand
    bot.bot.set_my_commands([
        BotCommand("buscar", "Buscar filmes/séries"),
        BotCommand("baixar", "Baixar link magnet diretamente"),
        BotCommand("downloads", "Ver o progresso dos torrents"),
        BotCommand("help", "Menu de Ajuda")
    ])
    print("🚀 Bot Corsário iniciado com sucesso e Comandos de Menu!")
    bot.bot.infinity_polling()