#!/bin/sh
set -eu
cd "$(dirname "$0")"
dest=../huggingface/Motion2Meaning-Bench
mkdir -p "$dest/data"
for file in concept.png data/dev.parquet data/test.parquet Motion2Meaning-Bench.zip; do
    if [ ! -e "$dest/$file" ]; then
        if [ "$file" = Motion2Meaning-Bench.zip ]; then
            cat "$file.aa" "$file.ab" > "$dest/$file"
        else
            cp "$file" "$dest/$file"
        fi
    fi
done
cd "$dest"
shasum -a 256 -c SHA256SUMS
