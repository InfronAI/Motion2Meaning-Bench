# Read the silent video in `/app/input.mp4`

Lip-read one Mandarin syllable. The fixed list in `/app/vocabulary.json`
maps characters to pinyin with a final tone number. Choose one character.
Write that character in `text` and in the sole fact `meaning`. Do not submit pinyin.

Use only this clip. Do not look up labels, other clips or reference answers.
You may use Python, Pillow and FFmpeg offline.

Write one UTF-8 JSON object to `/app/output/answer.json` (at most 16 KiB).
Include exactly two fields, `text` and `facts`. Use a nonempty string of up to
512 characters for `text`. Use an object for `facts`, with one string of up to
64 characters per field. Omit commentary, code fences and alternatives.

The reward is 1 when the complete normalized fact set matches and 0 otherwise.
Transcript accuracy is recorded separately.
