FROM python:3.11-slim

# Instala FFmpeg e o cliente Docker para comandos internos
RUN apt-get update && apt-get install -y \
    ffmpeg \
    docker.io \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# Garante que a pasta de download exista
RUN mkdir -p /app/nextcloud_data

CMD ["python", "downloader_bot.py"]