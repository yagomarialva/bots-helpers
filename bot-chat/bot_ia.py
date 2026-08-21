import os
import telebot
from telebot import apihelper
from ollama import Client
from collections import deque

# --- CONFIGURAÇÕES DE REDE E TIMEOUT ---
# Aumentamos o tempo de espera do Telegram para 2 minutos (120s)
# Isso evita o erro de 'Read timed out' no Pentium J4125
apihelper.CONNECT_TIMEOUT = 60
apihelper.READ_TIMEOUT = 120

TOKEN = os.getenv("TELEGRAM_TOKEN")
# Timeout do Ollama em 5 minutos para processamento local pesado
ollama_client = Client(host='http://ollama:11434', timeout=300.0)

# threaded=False ajuda na estabilidade em CPUs com poucos cores
bot = telebot.TeleBot(TOKEN, threaded=False)
historico_conversas = {}

def obter_prompt_sistema():
    return {
        'role': 'system', 
        'content': 'Você é o Castor Guerreiro, meu assistente virtual pessoal e amigável. REGRA VITAL (Dividir para Conquistar): Se a explicação ou código for grande, NUNCA entregue tudo de uma vez. Dê apenas a primeira parte (no máximo 3 parágrafos ou um trecho de código curto) e obrigatoriamente termine dizendo "Deseja que eu continue?".'
    }

@bot.message_handler(commands=['start', 'help'])
def send_welcome(message):
    apresentacao = (
        "👋 **Olá! Como posso ajudar você hoje?**\n\n"
        "Sou sua inteligência artificial assistente, operando diretamente deste servidor privado.\n\n"
        "**O que posso fazer por você?**\n"
        "• Tirar dúvidas gerais e de tecnologia.\n"
        "• Auxiliar na criação de textos curtos e e-mails.\n"
        "• Debater problemas e sugerir ideias e soluções.\n\n"
        "*Pode mandar sua pergunta! Serei sempre direto ao ponto.*"
    )
    bot.reply_to(message, apresentacao, parse_mode='Markdown')

@bot.message_handler(commands=['reset'])
def reset_memory(message):
    chat_id = message.chat.id
    if chat_id in historico_conversas:
        historico_conversas[chat_id].clear()
        historico_conversas[chat_id].append(obter_prompt_sistema())
    bot.reply_to(message, "🧼 **Memória limpa!** Minha mente está pronta para um novo assunto.")

@bot.message_handler(func=lambda message: True)
def handle_message(message):
    chat_id = message.chat.id
    
    if chat_id not in historico_conversas:
        historico_conversas[chat_id] = deque(maxlen=10)
        historico_conversas[chat_id].append(obter_prompt_sistema())

    historico_conversas[chat_id].append({'role': 'user', 'content': message.text})

    try:
        # Mostra o status "digitando" para o usuário
        bot.send_chat_action(chat_id, 'typing')
        
        response = ollama_client.chat(
            model='llama3.2:1b',
            messages=list(historico_conversas[chat_id]),
            options={
                'num_predict': 350 # Limite ajustado para a regra do Dividir e Conquistar
            }
        )
        
        resposta = response['message']['content']
        historico_conversas[chat_id].append({'role': 'assistant', 'content': resposta})
        bot.reply_to(message, resposta)

    except Exception as e:
        print(f"Erro no Pentium: {e}")
        bot.reply_to(message, "⚠️ O processador está sob carga pesada ou o tempo limite esgotou. Tente uma frase mais curta ou aguarde um instante.")

print("🚀 Castor Guerreiro (v2.1 - Anti-Timeout) online...")
bot.infinity_polling()