# Motion2Meaning · Silent video understanding

Translate the isolated Taiwan Sign Language word or phrase into Simplified Chinese. For numbers, use Chinese numerals or Arabic digits. Use only meaning in facts. Give a concise translation without describing the hands.

Use only this clip. Do not look up the dataset, labels, references or other examples.
Return one UTF-8 JSON object with exactly two fields. Write the full transcription, translation or description in `text` (at most 512 characters). In `facts`, give one string value per required field (at most 64 characters each). Omit unstated information, reasoning, code fences and alternatives.

Use `/app/response-tsl-v1.json` for an unrelated format example and any fixed vocabulary.

All normalized facts must match. Extra, missing or incorrect facts receive zero credit. Transcription errors are measured separately where applicable.

## File delivery

Analyze `/app/input.mp4` offline with Python, Pillow or FFmpeg. Write one answer to `/app/output/answer.json` (at most 16 KiB).
