FROM python:3.12-slim-bookworm@sha256:e697c81897302a4c4333bade000d98038fbb21eb064f8ee1fd42d02ebcd9d337
RUN --mount=type=cache,target=/wheels,id=m2m-video,sharing=locked \
    set -eu; \
    set -- imageio-ffmpeg==0.6.0 pillow==11.3.0; \
    python -m pip install --no-index --find-links=/wheels "$@" 2>/dev/null || \
        python -m pip install --no-cache-dir "$@"; \
    ln -s "$(python -c 'import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())')" /usr/local/bin/ffmpeg; \
    ffmpeg -version
WORKDIR /app
RUN useradd --uid 10001 --create-home participant && \
    install -d -o participant -g participant /app/output && \
    install -o participant -g participant -m 0644 /dev/null /app/output/answer.json
COPY input.mp4 /app/input.mp4
COPY vocabulary.json /app/vocabulary.json
