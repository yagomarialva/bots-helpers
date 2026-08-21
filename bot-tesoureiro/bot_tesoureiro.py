import os
import telebot
import openpyxl
import shutil
from datetime import datetime
from telebot import types

# ==========================================
# CONFIGURAÇÕES BASE E .ENV
# ==========================================
TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = int(os.getenv("CHAT_ID"))
bot = telebot.TeleBot(TOKEN)

# Pasta raiz onde as planilhas e arquivos ficarão salvos (mapeada no Docker)
BASE_DIR = os.getenv("BASE_DIR", "/app/dados_tesouraria")
PLANILHA_MAE = os.path.join(BASE_DIR, "Planilha_Mae.xlsx")

ids_raw = os.getenv("AUTORIZADOS", str(CHAT_ID))
LISTA_BRANCA = [int(i.strip()) for i in ids_raw.split(",") if i.strip()]

# ==========================================
# AUTOCOMPLETE E UI
# ==========================================
def configurar_commands():
    commands = [
        types.BotCommand("cota", "Registrar cota (ENVIAR COM FOTO)"),
        types.BotCommand("pix", "Registrar PIX (ENVIAR COM FOTO)"),
        types.BotCommand("venda", "Registrar venda de jornais"),
        types.BotCommand("resumo", "Ver balanço do mês atual"),
        types.BotCommand("help", "Instruções de uso"),
        types.BotCommand("meuid", "Descobrir seu ID Telegram")
    ]
    bot.set_my_commands(commands)

# ==========================================
# GESTÃO DINÂMICA DE ARQUIVOS (LOCAL)
# ==========================================
def garantir_infraestrutura():
    agora = datetime.now()
    ano = str(agora.year)
    meses = {1:'Janeiro', 2:'Fevereiro', 3:'Marco', 4:'Abril', 5:'Maio', 6:'Junho', 
             7:'Julho', 8:'Agosto', 9:'Setembro', 10:'Outubro', 11:'Novembro', 12:'Dezembro'}
    mes_nome = meses[agora.month]

    path_ano = os.path.join(BASE_DIR, ano)
    path_mes = os.path.join(path_ano, mes_nome)
    path_filha = os.path.join(path_mes, f"Relatorio_{mes_nome}_{ano}.xlsx")

    # Cria as pastas do ano e do mês se não existirem
    os.makedirs(path_mes, exist_ok=True)

    # Copia a planilha mãe se a do mês ainda não existir
    if not os.path.exists(path_filha):
        if not os.path.exists(PLANILHA_MAE):
            raise Exception(f"Planilha Mãe não encontrada em: {PLANILHA_MAE}")
        shutil.copy2(PLANILHA_MAE, path_filha)
    
    return path_mes, path_filha

# ==========================================
# FUNÇÕES DE APOIO
# ==========================================
def tratar_valor(valor_str):
    return float(valor_str.replace(',', '.'))

def encontrar_linha_vazia(ws, coluna_alvo, linha_inicio):
    linha = linha_inicio
    while ws[f"{coluna_alvo}{linha}"].value:
        linha += 1
    return linha

# ==========================================
# HANDLERS
# ==========================================
@bot.message_handler(commands=['start', 'help'])
def handle_help(m):
    if m.from_user.id not in LISTA_BRANCA: return 
    msg = (
        "📕 **Manual do Bot Iskra**\n"
        "━━━━━━━━━━━━━━━\n"
        "📸 **COM COMPROVANTE (Legenda da Foto):**\n"
        "💰 `/cota [Nome] [Mês_Ref] [Valor]`\n"
        "🏦 `/pix [Pagador] [Valor]`\n\n"
        "⌨️ **APENAS TEXTO:**\n"
        "📰 `/venda [Qtd] [Militante] [Valor]`\n"
        "📊 `/resumo` - Totais do mês\n"
        "━━━━━━━━━━━━━━━\n"
        "⚠️ *Cotas e PIX exigem foto do comprovante!*"
    )
    bot.reply_to(m, msg, parse_mode="Markdown")

@bot.message_handler(commands=['cota', 'pix'])
def handle_text_only_blocked(m):
    if m.from_user.id not in LISTA_BRANCA: return
    bot.reply_to(m, f"⚠️ O comando `{m.text.split()[0]}` requer que envies a **foto do comprovante** e escrevas o comando na **legenda**!", parse_mode="Markdown")

@bot.message_handler(commands=['venda'])
def handle_venda(m):
    if m.from_user.id not in LISTA_BRANCA: return
    partes = m.text.split()
    if len(partes) < 4:
        return bot.reply_to(m, "⚠️ Use: `/venda [Qtd] [Militante] [Valor]`")
    
    msg_status = bot.reply_to(m, "⏳ Registrando jornais...")
    try:
        _, caminho_planilha = garantir_infraestrutura()
        wb = openpyxl.load_workbook(caminho_planilha)
        ws = wb["Relatório da Semana"]
        
        linha = encontrar_linha_vazia(ws, "F", 26) 
        ws[f"F{linha}"], ws[f"H{linha}"], ws[f"J{linha}"] = int(partes[1]), partes[2], tratar_valor(partes[3])
        
        wb.save(caminho_planilha)
        bot.edit_message_text(f"📰 **Venda Registrada!**\n👤 {partes[2]} | 💰 R$ {partes[3]}", m.chat.id, msg_status.message_id, parse_mode="Markdown")
    except Exception as e:
        bot.edit_message_text(f"❌ Erro: {str(e)}", m.chat.id, msg_status.message_id)

@bot.message_handler(commands=['resumo'])
def handle_resumo(m):
    if m.from_user.id not in LISTA_BRANCA: return
    
    # Pega o mês (se o usuário digitou, ex: /resumo fevereiro)
    partes = m.text.lower().split()
    agora = datetime.now()
    ano = str(agora.year)
    
    meses_validos = {
        'janeiro': 'Janeiro', 'fevereiro': 'Fevereiro', 'marco': 'Marco', 'março': 'Marco',
        'abril': 'Abril', 'maio': 'Maio', 'junho': 'Junho', 'julho': 'Julho',
        'agosto': 'Agosto', 'setembro': 'Setembro', 'outubro': 'Outubro',
        'novembro': 'Novembro', 'dezembro': 'Dezembro'
    }

    if len(partes) > 1:
        mes_input = partes[1]
        if mes_input in meses_validos:
            mes_nome = meses_validos[mes_input]
        else:
            bot.reply_to(m, "⚠️ Mês inválido. Tente: `/resumo fevereiro` ou apenas `/resumo`", parse_mode="Markdown")
            return
    else:
        meses_num = {1:'Janeiro', 2:'Fevereiro', 3:'Marco', 4:'Abril', 5:'Maio', 6:'Junho', 
                     7:'Julho', 8:'Agosto', 9:'Setembro', 10:'Outubro', 11:'Novembro', 12:'Dezembro'}
        mes_nome = meses_num[agora.month]

    path_planilha = os.path.join(BASE_DIR, ano, mes_nome, f"Relatorio_{mes_nome}_{ano}.xlsx")

    if not os.path.exists(path_planilha):
        bot.reply_to(m, f"❌ Não encontrei a planilha em:\n`{path_planilha}`", parse_mode="Markdown")
        return

    msg_status = bot.reply_to(m, f"⏳ Calculando balanço de {mes_nome} (Lendo fechamento J108)...")
    
    try:
        wb = openpyxl.load_workbook(path_planilha, data_only=True)
        
        total_mes = 0.0
        abas_lidas = 0

        # Varre todas as abas
        for nome_aba in wb.sheetnames:
            if nome_aba.startswith("Relatório da Semana") and nome_aba != "Relatório da Semana":
                ws_atual = wb[nome_aba]
                
                # Pega EXATAMENTE o valor da J108 (Valor total depositado)
                val = ws_atual["J108"].value
                if val is not None:
                    try:
                        if isinstance(val, str):
                            val = val.replace(',', '.')
                        total_mes += float(val)
                    except (ValueError, TypeError):
                        pass
                        
                abas_lidas += 1

        if abas_lidas == 0:
            bot.edit_message_text(f"⚠️ Nenhuma aba de semana preenchida foi encontrada na planilha de {mes_nome}.", m.chat.id, msg_status.message_id)
            return
        
        # Como agora lemos apenas o valor final, simplificamos o relatório visual
        relatorio = (f"📊 **Balanço Mensal: {mes_nome}/{ano}**\n━━━━━━━━━━━━━━━\n"
                     f"🗂️ Semanas somadas: {abas_lidas}\n"
                     f"💰 **Total Depositado: R$ {total_mes:.2f}**")
                     
        bot.edit_message_text(relatorio, m.chat.id, msg_status.message_id, parse_mode="Markdown")
        
    except Exception as e:
        bot.edit_message_text(f"❌ Erro ao ler a planilha: {str(e)}", m.chat.id, msg_status.message_id)
@bot.message_handler(content_types=['photo', 'document'])
def handle_media_upload(m):
    if m.from_user.id not in LISTA_BRANCA: return
    caption = m.caption if m.caption else ""
    if not caption.startswith(('/cota', '/pix')): return

    partes = caption.split()
    cmd = partes[0]
    
    msg_status = bot.reply_to(m, "⏳ Processando comprovante localmente...")
    
    try:
        caminho_pasta, caminho_planilha = garantir_infraestrutura()
        
        # Faz o download do arquivo usando a própria biblioteca do Telegram
        f_id = m.photo[-1].file_id if m.photo else m.document.file_id
        f_info = bot.get_file(f_id)
        downloaded_file = bot.download_file(f_info.file_path)
        
        ext = ".jpg" if m.photo else f".{m.document.file_name.split('.')[-1]}"
        nome_arquivo = f"comprovante_{datetime.now().strftime('%H%M%S')}{ext}"
        caminho_arquivo = os.path.join(caminho_pasta, nome_arquivo)
        
        # Salva a imagem/documento na pasta do mês
        with open(caminho_arquivo, 'wb') as new_file:
            new_file.write(downloaded_file)

        # Atualiza a planilha
        wb = openpyxl.load_workbook(caminho_planilha)
        ws = wb["Relatório da Semana"]
        
        if cmd == '/cota':
            nome = " ".join(partes[1:-2])
            mes_ref = partes[-2]
            valor = tratar_valor(partes[-1])
            idx = encontrar_linha_vazia(ws, "B", 9)
            ws[f"B{idx}"], ws[f"D{idx}"], ws[f"F{idx}"], ws[f"H{idx}"] = nome, mes_ref, valor, nome_arquivo
        else:
            pagador = " ".join(partes[1:-1])
            valor = tratar_valor(partes[-1])
            idx = encontrar_linha_vazia(ws, "D", 45)
            ws[f"C{idx}"], ws[f"D{idx}"], ws[f"J{idx}"], ws[f"L{idx}"] = datetime.now().strftime("%d/%m"), pagador, valor, nome_arquivo

        wb.save(caminho_planilha)
        bot.edit_message_text(f"✅ {cmd.replace('/','').upper()} Registrada com sucesso!", m.chat.id, msg_status.message_id)
    except Exception as e:
        bot.edit_message_text(f"❌ Erro: {str(e)}", m.chat.id, msg_status.message_id)

# ==========================================
# COMANDO MEUID
# ==========================================
@bot.message_handler(commands=['meuid'])
def handle_meuid(m):
    msg = f"🆔 Seu ID é: `{m.from_user.id}`\n\nEnvie este número para liberar seu acesso!"
    bot.reply_to(m, msg, parse_mode="Markdown")

# ==========================================
# PEGA-TUDO
# ==========================================
@bot.message_handler(func=lambda m: True, content_types=['text', 'photo', 'document', 'video', 'audio'])
def handle_unknown(m):
    if m.from_user.id in LISTA_BRANCA:
        handle_help(m)
    else:
        bot.reply_to(m, "⚠️ **Acesso Restrito.**\nEste bot é exclusivo para a Tesouraria.\nUse `/meuid` para descobrir sua identidade e solicitar acesso.")

# INICIAR
configurar_commands()
print("🚀 Bot Iskra Local Iniciado!")
bot.infinity_polling()