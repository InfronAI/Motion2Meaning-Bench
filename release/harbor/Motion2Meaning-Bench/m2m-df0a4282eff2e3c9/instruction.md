# Read the silent video in `/app/input.mp4`

Describe the main gesture briefly in Chinese in `text`. Ignore setup and
retraction. Give only `action` and `direction` in `facts`, using the Chinese
values from `/app/vocabulary.json`. Use the viewer's perspective.

A palm facing the camera moves across the image for a palm swipe.
A two-finger swipe uses the index and middle fingers. A flat palm facing
up or down moves vertically for a lift or drop. A push or pull travels
toward or away from the camera.

Use only this clip. Do not look up labels, other clips or reference answers.
You may use Python, Pillow and FFmpeg offline.

Write one UTF-8 JSON object to `/app/output/answer.json` (at most 16 KiB).
Include exactly two fields, `text` and `facts`. Use a nonempty string of up to
512 characters for `text`. Use an object for `facts`, with one string of up to
64 characters per field. Omit commentary, code fences and alternatives.

The reward is 1 when the complete normalized fact set matches and 0 otherwise.
Transcript accuracy is recorded separately.
