FROM python:3.13-slim
LABEL org.opencontainers.image.source=https://github.com/KnottyCord/spindle \
      org.opencontainers.image.description="Self-hosted Discord music bot" \
      org.opencontainers.image.licenses=MIT

# Experimental Spotify Connect (off unless SPOTIFY_CONNECT=true): go-librespot, a separate
# GPL-3.0 program (source: https://github.com/devgianlu/go-librespot), plus libopus for voice.
ARG GO_LIBRESPOT_VERSION=0.10.7
ARG GO_LIBRESPOT_SHA256=0712061edc269e935492c109c215c83d2998a240775789cb77d2a803f05fd816
RUN apt-get update \
 && apt-get install -y --no-install-recommends libasound2t64 libopus0 \
 && rm -rf /var/lib/apt/lists/* \
 && python -c "import urllib.request as u; u.urlretrieve('https://github.com/devgianlu/go-librespot/releases/download/v${GO_LIBRESPOT_VERSION}/go-librespot_linux_x86_64.tar.gz', '/tmp/glr.tgz')" \
 && echo "${GO_LIBRESPOT_SHA256}  /tmp/glr.tgz" | sha256sum -c - \
 && tar -xzf /tmp/glr.tgz -C /usr/local/bin go-librespot \
 && rm /tmp/glr.tgz

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["python", "-u", "main.py"]
