FROM python:3.12-slim-bookworm
RUN --mount=type=cache,target=/wheels,id=m2m-video,sharing=locked \
    set -eu; \
    set -- imageio-ffmpeg==0.6.0 pillow==11.3.0; \
    python -m pip install --no-index --find-links=/wheels "$@" 2>/dev/null || \
        python -m pip install --no-cache-dir "$@"; \
    ln -s "$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" /usr/local/bin/ffmpeg; \
    ffmpeg -version
WORKDIR /app
RUN mkdir -p /app/output && touch /app/output/answer.json
COPY input.mp4 /app/input.mp4
COPY response-syllables-v1.json /app/response-syllables-v1.json
