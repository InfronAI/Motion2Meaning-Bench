# Motion2Meaning · Silent video understanding

Lip-read the complete six-word English command. Write the verb, color, preposition, letter, number word and final word in order. Use only action, color, letter and digit in facts. Give the spoken verb, color word, single letter and one Arabic digit respectively.

Use only this clip. Do not look up the dataset, labels, references or other examples.
Return one UTF-8 JSON object with exactly two fields. Write the full transcription, translation or description in `text` (at most 512 characters). In `facts`, give one string value per required field (at most 64 characters each). Omit unstated information, reasoning, code fences and alternatives.

Use `/app/response-grid-v1.json` for an unrelated format example and any fixed vocabulary.

All normalized facts must match. Extra, missing or incorrect facts receive zero credit. Transcription errors are measured separately where applicable.

## File delivery

Analyze `/app/input.mp4` offline with Python, Pillow or FFmpeg. Write one answer to `/app/output/answer.json` (at most 16 KiB).
