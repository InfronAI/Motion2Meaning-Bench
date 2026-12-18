# Read the silent video in `/app/input.mp4`

Read the synthetic pen motion from left to right, then top to bottom.
The orange tip means pen down. Gray means pen up. No ink remains on the page. Transcribe the whole message in Simplified Chinese in `text`.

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

Use only this clip. Do not look up labels, other clips or reference answers.
You may use Python, Pillow and FFmpeg offline.

Write one UTF-8 JSON object to `/app/output/answer.json` (at most 16 KiB).
Include exactly two fields, `text` and `facts`. Use a nonempty string of up to
512 characters for `text`. Use an object for `facts`, with one string of up to
64 characters per field. Omit commentary, code fences and alternatives.

The reward is 1 when the complete normalized fact set matches and 0 otherwise.
Transcript accuracy is recorded separately.
