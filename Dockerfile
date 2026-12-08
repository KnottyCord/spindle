FROM python:3.13-slim
LABEL org.opencontainers.image.source=https://github.com/KnottyCord/spindle \
      org.opencontainers.image.description="Self-hosted Discord music bot" \
      org.opencontainers.image.licenses=MIT
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-u", "main.py"]
