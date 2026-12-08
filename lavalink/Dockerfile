# Lavalink with the youtube-source plugin and Spindle's config built in,
# so an image update is all a self-hoster needs. CI rebuilds it daily
# whenever youtube-source publishes a new snapshot.
FROM ghcr.io/lavalink-devs/lavalink:4.2.2-alpine
ARG YTS_VERSION
LABEL org.opencontainers.image.source=https://github.com/KnottyCord/spindle \
      org.opencontainers.image.description="Lavalink for Spindle, with youtube-source ${YTS_VERSION}" \
      dev.lavalink.youtube.version=${YTS_VERSION}
USER root
RUN test -n "$YTS_VERSION" && mkdir -p /opt/Lavalink/plugins \
 && wget -qO /opt/Lavalink/plugins/youtube-plugin.jar \
    "https://maven.lavalink.dev/snapshots/dev/lavalink/youtube/youtube-plugin/${YTS_VERSION}/youtube-plugin-${YTS_VERSION}.jar" \
 && chown -R lavalink /opt/Lavalink/plugins
USER lavalink
COPY application.yml /opt/Lavalink/application.yml
