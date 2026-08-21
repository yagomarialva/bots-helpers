FROM python:3.12-slim

# Instala dependências de sistema para compilar algumas libs se necessário
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copia e instala as dependências do Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o código do bot
COPY . .

# Comando para rodar o bot
CMD ["python", "bot_corsario.py"]