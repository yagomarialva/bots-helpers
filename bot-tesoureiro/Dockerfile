FROM python:3.12-slim

WORKDIR /app

# Instala dependências de build!!
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Inicia o bot
CMD ["python", "bot_tesoureiro.py"]