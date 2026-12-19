# Motion2Meaning · Development results

Each row links to an archived run from one of nine task families. Denominators include invalid responses. See the [test report](README.md).

## Individual and paired results

| Development | Input | Both correct | Correct clips | Target hits | Valid format |
| --- | --- | ---: | ---: | ---: | ---: |
| [Words across three modalities](http://127.0.0.1:8765/#/board?suite=46b3ead8c310&track=all&metric=pair) | [Native](runs/qwen3vl-words-native-dev.json) | 0/6 | 0/12 | 0/12 | 8/12 |
| [Words across three modalities](http://127.0.0.1:8765/#/board?suite=46b3ead8c310&track=all&metric=pair) | [Agent](runs/qwen3vl-words-board-dev.json) | 1/6 | 3/12 | 3/12 | 3/12 |
| [Digits across three modalities](http://127.0.0.1:8765/#/board?suite=dffe69473120&track=all&metric=pair) | [Native](runs/qwen3vl-digits-native-dev.json) | 0/12 | 0/24 | 0/24 | 20/24 |
| [Digits across three modalities](http://127.0.0.1:8765/#/board?suite=dffe69473120&track=all&metric=pair) | [Agent](runs/qwen3vl-digits-board-dev.json) | 1/12 | 5/24 | 5/24 | 16/24 |
| [Mandarin lip reading](http://127.0.0.1:8765/#/board?suite=a1236338d401&track=all&metric=pair) | [Native](runs/qwen3vl-lip-native-dev.json) | 0/8 | 0/16 | 0/16 | 13/16 |
| [Mandarin lip reading](http://127.0.0.1:8765/#/board?suite=a1236338d401&track=all&metric=pair) | [Agent](runs/qwen3vl-lip-board-dev.json) | 0/8 | 0/16 | 0/16 | 0/16 |
| [Mandarin syllables](http://127.0.0.1:8765/#/board?suite=2bdfdf1d8736&track=all&metric=pair) | [Native](runs/qwen3vl-syllables-native-dev.json) | 0/12 | 2/24 | 2/24 | 22/24 |
| [Mandarin syllables](http://127.0.0.1:8765/#/board?suite=2bdfdf1d8736&track=all&metric=pair) | [Agent](runs/qwen3vl-syllables-board-dev.json) | 0/12 | 0/24 | 0/24 | 0/24 |
| [English commands](http://127.0.0.1:8765/#/board?suite=9e4a944e736b&track=all&metric=pair) | [Native](runs/qwen3vl-grid-native-dev.json) | 0/4 | 0/8 | 0/8 | 4/8 |
| [English commands](http://127.0.0.1:8765/#/board?suite=9e4a944e736b&track=all&metric=pair) | [Agent](runs/qwen3vl-grid-board-dev.json) | 0/4 | 0/8 | 0/8 | 2/8 |
| [Chinese National Sign Language](http://127.0.0.1:8765/#/board?suite=3d8c8829aabf&track=all&metric=pair) | [Native](runs/qwen3vl-csl-native-dev.json) | 0/10 | 0/20 | 0/20 | 13/20 |
| [Chinese National Sign Language](http://127.0.0.1:8765/#/board?suite=3d8c8829aabf&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-board-dev.json) | 0/10 | 0/20 | 0/20 | 0/20 |
| [Chinese National Sign Language with sparse frames](http://127.0.0.1:8765/#/board?suite=561e3262dbe6&track=all&metric=pair) | [Native](runs/qwen3vl-csl-sparse-native-dev.json) | 0/24 | 0/48 | 0/48 | 39/48 |
| [Chinese National Sign Language with sparse frames](http://127.0.0.1:8765/#/board?suite=561e3262dbe6&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-sparse-board-dev.json) | 0/24 | 0/48 | 0/48 | 18/48 |
| [Taiwan Sign Language](http://127.0.0.1:8765/#/board?suite=7de5b1b3efcf&track=all&metric=pair) | [Native](runs/qwen3vl-sign-native-dev.json) | 0/4 | 0/8 | 0/8 | 8/8 |
| [Taiwan Sign Language](http://127.0.0.1:8765/#/board?suite=7de5b1b3efcf&track=all&metric=pair) | [Agent](runs/qwen3vl-sign-board-dev.json) | 0/4 | 0/8 | 0/8 | 4/8 |
| [Touchless gestures](http://127.0.0.1:8765/#/board?suite=4d05fbc3559b&track=all&metric=pair) | [Native](runs/qwen3vl-gesture-native-dev.json) | 0/6 | 2/12 | 3/12 | 10/12 |
| [Touchless gestures](http://127.0.0.1:8765/#/board?suite=4d05fbc3559b&track=all&metric=pair) | [Agent](runs/qwen3vl-gesture-board-dev.json) | 0/6 | 1/12 | 2/12 | 12/12 |

## Three ways to express the same message

| Development | Method | Lip reading | Writing | Sign language | All three correct |
| --- | --- | ---: | ---: | ---: | ---: |
| Words across three modalities | [Native](runs/qwen3vl-words-native-dev.json) | 0/4 | 0/4 | 0/4 | 0/4 |
| Words across three modalities | [Agent](runs/qwen3vl-words-board-dev.json) | 0/4 | 3/4 | 0/4 | 0/4 |
| Digits across three modalities | [Native](runs/qwen3vl-digits-native-dev.json) | 0/8 | 0/8 | 0/8 | 0/8 |
| Digits across three modalities | [Agent](runs/qwen3vl-digits-board-dev.json) | 0/8 | 5/8 | 0/8 | 0/8 |

## Lip reading and transcription

| Development | Method | Exact transcripts | CER | Valid answers |
| --- | --- | ---: | ---: | ---: |
| Mandarin lip reading | [Native](runs/qwen3vl-lip-native-dev.json) | 0/16 | 118.5% | 13/16 |
| Mandarin lip reading | [Agent](runs/qwen3vl-lip-board-dev.json) | 0/16 | 100.0% | 0/16 |
| Mandarin syllables | [Native](runs/qwen3vl-syllables-native-dev.json) | 2/24 | 91.7% | 22/24 |
| Mandarin syllables | [Agent](runs/qwen3vl-syllables-board-dev.json) | 0/24 | 100.0% | 0/24 |
| English commands | [Native](runs/qwen3vl-grid-native-dev.json) | 0/8 | 116.6% | 4/8 |
| English commands | [Agent](runs/qwen3vl-grid-board-dev.json) | 0/8 | 117.2% | 2/8 |

## Sign language and camera angle

| Development | Method | Front | Left | Both views correct |
| --- | --- | ---: | ---: | ---: |
| Chinese National Sign Language | [Native](runs/qwen3vl-csl-native-dev.json) | 0/10 | 0/10 | 0/10 |
| Chinese National Sign Language | [Agent](runs/qwen3vl-csl-board-dev.json) | 0/10 | 0/10 | 0/10 |
| Chinese National Sign Language with sparse frames | [Native](runs/qwen3vl-csl-sparse-native-dev.json) | 0/24 | 0/24 | 0/24 |
| Chinese National Sign Language with sparse frames | [Agent](runs/qwen3vl-csl-sparse-board-dev.json) | 0/24 | 0/24 | 0/24 |
