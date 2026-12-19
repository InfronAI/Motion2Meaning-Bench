# Motion2Meaning · Silent video understanding

Describe the main touchless gesture briefly in Chinese from the viewer's perspective. Ignore preparation and retraction. Use only action and direction in facts. A palm swipe moves across the image with the palm facing the camera. A two-finger swipe uses the index and middle fingers. A flat palm facing up or down moves vertically for a lift or drop. A push or pull moves along the camera axis. Use the Chinese values in the supplied vocabulary.

Use only this clip. Do not look up the dataset, labels, references or other examples.
Return one UTF-8 JSON object with exactly two fields. Write the full transcription, translation or description in `text` (at most 512 characters). In `facts`, give one string value per required field (at most 64 characters each). Omit unstated information, reasoning, code fences and alternatives.

Use `/app/response-gesture-v1.json` for an unrelated format example and any fixed vocabulary.

All normalized facts must match. Extra, missing or incorrect facts receive zero credit. Transcription errors are measured separately where applicable.

## File delivery

Analyze `/app/input.mp4` offline with Python, Pillow or FFmpeg. Write one answer to `/app/output/answer.json` (at most 16 KiB).
