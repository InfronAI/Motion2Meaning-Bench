# Motion2Meaning · Silent video understanding

Read the synthetic inkless writing from left to right, then top to bottom. The orange ring means pen down and gray means pen up. Write the full message in Simplified Chinese.

In `facts`, include every stated fact and omit unstated fields.
Use the Chinese words from the message unless a format is specified.

| Field | Value |
| --- | --- |
| `event` | Main action or event in positive form. Keep it when the time changes. |
| `object` | The affected person or item, separate from the event. |
| `quantity`, `unit` | Arabic numerals and the separate Chinese measure word. |
| `weekday` | Monday is 1 and Sunday is 7. |
| `time`, `previous_time` | Use 24-hour HH:MM or the Chinese word for now. Put a corrected time in `time` and the superseded time in `previous_time`. |
| `place`, `direction` | Omit prepositions. Separate a direction character from the place noun. |
| `negated` | Use "1" for a prohibition or negation. Otherwise omit it or use "0". |

Use only this clip. Do not look up the dataset, labels, references or other examples.
Return one UTF-8 JSON object with exactly two fields. Write the full transcription, translation or description in `text` (at most 512 characters). In `facts`, give one string value per required field (at most 64 characters each). Omit unstated information, reasoning, code fences and alternatives.

Use `/app/response-message.json` for an unrelated format example and any fixed vocabulary.

All normalized facts must match. Extra, missing or incorrect facts receive zero credit. Transcription errors are measured separately where applicable.

## File delivery

Analyze `/app/input.mp4` offline with Python, Pillow or FFmpeg. Write one answer to `/app/output/answer.json` (at most 16 KiB).
