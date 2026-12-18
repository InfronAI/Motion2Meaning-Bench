"""English instructions for independent, one-clip Harbor tasks."""

COMMON = """Use only this clip. Do not look up labels, other clips or reference answers.
You may use Python, Pillow and FFmpeg offline.

Write one UTF-8 JSON object to `/app/output/answer.json` (at most 16 KiB).
Include exactly two fields, `text` and `facts`. Use a nonempty string of up to
512 characters for `text`. Use an object for `facts`, with one string of up to
64 characters per field. Omit commentary, code fences and alternatives.

The reward is 1 when the complete normalized fact set matches and 0 otherwise.
Transcript accuracy is recorded separately."""

PEN = "The orange tip means pen down. Gray means pen up. No ink remains on the page."

MESSAGES = f"""Read the synthetic pen motion from left to right, then top to bottom.
{PEN} Transcribe the whole message in Simplified Chinese in `text`.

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
| `negated` | Use "1" for a prohibition or negation. Otherwise omit it or use "0". |"""

SIGN = """Translate the isolated sign into a short Simplified Chinese word or phrase.
Put it in `text` and give its concise meaning in `facts.meaning`.
Do not describe the hands. Include no other facts."""

UNIQUE = {
    "writing": MESSAGES,
    "controlled": MESSAGES,
    "lip": """Read the speaker's lips and transcribe the whole Mandarin sentence
in Simplified Chinese in `text`. In `facts`, give only `action`, the main verb
as spoken. Omit the subject, object, aspect particles and complements from the verb.""",
    "grid": """Lip-read a six-word English command. In `text`, write the verb, color,
preposition, letter, number word and final word in order.
In `facts`, give only `action`, `color`, `letter` and `digit`. Use the spoken verb,
the color word, one English letter and one Arabic digit respectively.""",
    "csl": "This is a Chinese National Sign Language clip filmed from the front or left.\n" + SIGN,
    "csl-sparse": "These are sparse frames of Chinese National Sign Language in time order.\n"
    + SIGN,
    "sign": "This is Taiwan Sign Language. Use Chinese numerals or Arabic digits for numbers.\n"
    + SIGN,
    "syllables": """Lip-read one Mandarin syllable. The fixed list in `/app/vocabulary.json`
maps characters to pinyin with a final tone number. Choose one character.
Write that character in `text` and in the sole fact `meaning`. Do not submit pinyin.""",
    "gesture": """Describe the main gesture briefly in Chinese in `text`. Ignore setup and
retraction. Give only `action` and `direction` in `facts`, using the Chinese
values from `/app/vocabulary.json`. Use the viewer's perspective.

A palm facing the camera moves across the image for a palm swipe.
A two-finger swipe uses the index and middle fingers. A flat palm facing
up or down moves vertically for a lift or drop. A push or pull travels
toward or away from the camera.""",
}
WORD = {
    "write": "Identify the Simplified Chinese character written by the moving pen. " + PEN,
    "lip": "Lip-read one monosyllabic Mandarin word.",
    "sign": "Read one Chinese National Sign Language word from ordered frontal frames.",
}
DIGIT = {
    "write": "Read the Chinese digits written from left to right. " + PEN,
    "lip": "Lip-read the Mandarin digits in order.",
    "sign": "Read the Taiwan Sign Language digits in order.",
}


def instruction(family, mode):
    if family == "words":
        body = (
            WORD[mode]
            + """
Choose one character from the fixed list in `/app/vocabulary.json`.
Write the same character in `text` and in the sole fact `meaning`."""
        )
    elif family == "digits":
        body = (
            DIGIT[mode]
            + """
There may be one digit or several, including repeats. Write the sequence
in Chinese numerals in `text`. For the sole fact `number`, use a string of
Arabic digits in the same order, without spaces or separators."""
        )
    else:
        body = UNIQUE[family]
    return f"# Read the silent video in `/app/input.mp4`\n\n{body}\n\n{COMMON}\n"
