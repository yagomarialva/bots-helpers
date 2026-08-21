# 🤖 Bots Helpers

Um ecossistema centralizado de bots do Telegram, desenvolvidos para automatizar tarefas cotidianas, gerenciar servidores e facilitar fluxos de trabalho. Todos os bots são projetados para rodar via Docker e integrados ao Telegram.

## 📦 Estrutura dos Bots

Abaixo estão os bots contidos neste repositório e suas respectivas funcionalidades:

### 1. 🦫 Bot-Chat (Castor Guerreiro)
Assistente virtual com inteligência artificial integrado ao **Ollama** (Llama 3.2 1B / DeepSeek R1).
- **Personalidade**: Assistente pessoal e amigável (Originalmente um torcedor fanático do Fluminense).
- **Funcionalidades**: Responde a mensagens via Telegram utilizando a regra do *Dividir para Conquistar* (se a resposta for muito longa, ele pausa e pergunta se deseja continuar para não sobrecarregar o hardware).
- **Setup**: Requer o Ollama rodando localmente ou remotamente.

### 2. 🛡️ Bot-Sentinela
Bot responsável por monitorar a integridade do servidor host e orquestrar backups.
- **Funcionalidades**:
  - Verifica espaço em discos e pendrives.
  - Mede a temperatura da CPU (Raspberry Pi/Intel).
  - Executa rotinas de cópia e compressão (Backup de arquivos e DBs) sob demanda.

### 3. 📧 Bot-Tempmail
Um provedor de email temporário direto no Telegram, consumindo a API pública `mail.gw`.
- **Funcionalidades**: 
  - Cria um endereço de email temporário (`@arthas_...`).
  - Avisa automaticamente quando novos emails chegam na caixa de entrada usando *Long Polling*.
  - Exibe remetente, assunto e conteúdo.

### 4. 📹 Mr-Scrapper
Um bot focado no download e conversão de mídias do YouTube e redes sociais.
- **Funcionalidades**:
  - Download de vídeos (MP4) ou áudios (MP3).
  - Gera thumbnails da mídia baixada e envia diretamente no chat.
  - Possui um backend FastAPI + frontend em Angular para gerenciamento visual.

### 5. ☁️ Bot-Downloader
Integração direta com o seu servidor Nextcloud.
- **Funcionalidades**: 
  - Recebe arquivos ou links magnéticos pelo Telegram.
  - Realiza o download e sincroniza automaticamente para uma pasta mapeada dentro do seu volume de usuário do Nextcloud.

### 6. 🏴‍☠️ Bot-Corsário
Gerenciador de Torrents via **qBittorrent**.
- **Funcionalidades**:
  - Envia `.torrent` ou `magnet links` recebidos no chat para o servidor qBittorrent.
  - Monitora o status dos downloads remotamente.

### 7. 💰 Bot-Tesoureiro
Bot focado em gerenciamento financeiro e despesas.
- **Funcionalidades**:
  - Armazena histórico de transações, saídas e entradas com relatórios rápidos via chat.

---

## ⚙️ Instalação e Configuração

Todos os bots requerem a configuração de tokens de API do Telegram e configurações específicas de cada ambiente.

1. **Clone este repositório:**
   ```bash
   git clone https://github.com/yagomarialva/bots-helpers.git
   cd bots-helpers
   ```

2. **Configure as Variáveis de Ambiente:**
   Copie o arquivo de exemplo de variáveis e preencha com seus Tokens do Telegram (`BotFather`).
   ```bash
   cp .env.example .env
   ```
   *Atenção: Alguns bots específicos (ex: bot-chat e bot-tempmail) exigem um arquivo `.env` próprio dentro da pasta deles (detalhado no `.env.example`).*

3. **Suba com o Docker Compose:**
   Para subir todos os bots de uma vez (caso estejam mapeados no compose-root) ou suba individualmente entrando na pasta do bot desejado:
   ```bash
   cd bot-chat
   docker compose up -d --build
   ```

## 🔐 Segurança
- **NUNCA** faça o commit de arquivos `.env`! O arquivo `.gitignore` global do projeto já está configurado para barrar credenciais sensíveis.
- Mantenha seu `CHAT_ID` e lista de usuários `AUTORIZADOS` atualizada para impedir que terceiros utilizem os seus bots.

---
*Desenvolvido por Yago Marialva para facilitar o dia a dia!*
