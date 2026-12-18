# Motion2Meaning · 开发集分表

汇总九组新增任务中已归档的公开实验。每行链接到作业快照，表中分母包含格式无效的回答。详见[评测说明与测试结果](README.md)。

## 单题与成对结果

| 开发集 | 输入 | 成对全对 | 单题全对 | 目标命中 | 格式有效 |
| --- | --- | ---: | ---: | ---: | ---: |
| [三路认词](http://127.0.0.1:8765/#/board?suite=46b3ead8c310&track=all&metric=pair) | [Native](runs/qwen3vl-words-native-dev.json) | 0/6 | 0/12 | 0/12 | 8/12 |
| [三路认词](http://127.0.0.1:8765/#/board?suite=46b3ead8c310&track=all&metric=pair) | [Agent](runs/qwen3vl-words-board-dev.json) | 1/6 | 3/12 | 3/12 | 3/12 |
| [三路报数](http://127.0.0.1:8765/#/board?suite=dffe69473120&track=all&metric=pair) | [Native](runs/qwen3vl-digits-native-dev.json) | 0/12 | 0/24 | 0/24 | 20/24 |
| [三路报数](http://127.0.0.1:8765/#/board?suite=dffe69473120&track=all&metric=pair) | [Agent](runs/qwen3vl-digits-board-dev.json) | 1/12 | 5/24 | 5/24 | 16/24 |
| [普通话唇读](http://127.0.0.1:8765/#/board?suite=a1236338d401&track=all&metric=pair) | [Native](runs/qwen3vl-lip-native-dev.json) | 0/8 | 0/16 | 0/16 | 13/16 |
| [普通话唇读](http://127.0.0.1:8765/#/board?suite=a1236338d401&track=all&metric=pair) | [Agent](runs/qwen3vl-lip-board-dev.json) | 0/8 | 0/16 | 0/16 | 0/16 |
| [普通话口型辨音](http://127.0.0.1:8765/#/board?suite=2bdfdf1d8736&track=all&metric=pair) | [Native](runs/qwen3vl-syllables-native-dev.json) | 0/12 | 2/24 | 2/24 | 22/24 |
| [普通话口型辨音](http://127.0.0.1:8765/#/board?suite=2bdfdf1d8736&track=all&metric=pair) | [Agent](runs/qwen3vl-syllables-board-dev.json) | 0/12 | 0/24 | 0/24 | 0/24 |
| [英语口令](http://127.0.0.1:8765/#/board?suite=9e4a944e736b&track=all&metric=pair) | [Native](runs/qwen3vl-grid-native-dev.json) | 0/4 | 0/8 | 0/8 | 4/8 |
| [英语口令](http://127.0.0.1:8765/#/board?suite=9e4a944e736b&track=all&metric=pair) | [Agent](runs/qwen3vl-grid-board-dev.json) | 0/4 | 0/8 | 0/8 | 2/8 |
| [国家通用手语](http://127.0.0.1:8765/#/board?suite=3d8c8829aabf&track=all&metric=pair) | [Native](runs/qwen3vl-csl-native-dev.json) | 0/10 | 0/20 | 0/20 | 13/20 |
| [国家通用手语](http://127.0.0.1:8765/#/board?suite=3d8c8829aabf&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-board-dev.json) | 0/10 | 0/20 | 0/20 | 0/20 |
| [国家通用手语 · 抽帧](http://127.0.0.1:8765/#/board?suite=561e3262dbe6&track=all&metric=pair) | [Native](runs/qwen3vl-csl-sparse-native-dev.json) | 0/24 | 0/48 | 0/48 | 39/48 |
| [国家通用手语 · 抽帧](http://127.0.0.1:8765/#/board?suite=561e3262dbe6&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-sparse-board-dev.json) | 0/24 | 0/48 | 0/48 | 18/48 |
| [台湾手语](http://127.0.0.1:8765/#/board?suite=7de5b1b3efcf&track=all&metric=pair) | [Native](runs/qwen3vl-sign-native-dev.json) | 0/4 | 0/8 | 0/8 | 8/8 |
| [台湾手语](http://127.0.0.1:8765/#/board?suite=7de5b1b3efcf&track=all&metric=pair) | [Agent](runs/qwen3vl-sign-board-dev.json) | 0/4 | 0/8 | 0/8 | 4/8 |
| [隔空手势](http://127.0.0.1:8765/#/board?suite=4d05fbc3559b&track=all&metric=pair) | [Native](runs/qwen3vl-gesture-native-dev.json) | 0/6 | 2/12 | 3/12 | 10/12 |
| [隔空手势](http://127.0.0.1:8765/#/board?suite=4d05fbc3559b&track=all&metric=pair) | [Agent](runs/qwen3vl-gesture-board-dev.json) | 0/6 | 1/12 | 2/12 | 12/12 |

## 同一信息的三种表达

| 开发集 | 方法 | 口型 | 书写 | 手语 | 三路全对 |
| --- | --- | ---: | ---: | ---: | ---: |
| 三路认词 | [Native](runs/qwen3vl-words-native-dev.json) | 0/4 | 0/4 | 0/4 | 0/4 |
| 三路认词 | [Agent](runs/qwen3vl-words-board-dev.json) | 0/4 | 3/4 | 0/4 | 0/4 |
| 三路报数 | [Native](runs/qwen3vl-digits-native-dev.json) | 0/8 | 0/8 | 0/8 | 0/8 |
| 三路报数 | [Agent](runs/qwen3vl-digits-board-dev.json) | 0/8 | 5/8 | 0/8 | 0/8 |

## 唇读与转录

| 开发集 | 方法 | 转录全对 | CER | 有效答案 |
| --- | --- | ---: | ---: | ---: |
| 普通话唇读 | [Native](runs/qwen3vl-lip-native-dev.json) | 0/16 | 118.5% | 13/16 |
| 普通话唇读 | [Agent](runs/qwen3vl-lip-board-dev.json) | 0/16 | 100.0% | 0/16 |
| 普通话口型辨音 | [Native](runs/qwen3vl-syllables-native-dev.json) | 2/24 | 91.7% | 22/24 |
| 普通话口型辨音 | [Agent](runs/qwen3vl-syllables-board-dev.json) | 0/24 | 100.0% | 0/24 |
| 英语口令 | [Native](runs/qwen3vl-grid-native-dev.json) | 0/8 | 116.6% | 4/8 |
| 英语口令 | [Agent](runs/qwen3vl-grid-board-dev.json) | 0/8 | 117.2% | 2/8 |

## 手语与视角

| 开发集 | 方法 | 正面 | 左侧 | 双视角全对 |
| --- | --- | ---: | ---: | ---: |
| 国家通用手语 | [Native](runs/qwen3vl-csl-native-dev.json) | 0/10 | 0/10 | 0/10 |
| 国家通用手语 | [Agent](runs/qwen3vl-csl-board-dev.json) | 0/10 | 0/10 | 0/10 |
| 国家通用手语 · 抽帧 | [Native](runs/qwen3vl-csl-sparse-native-dev.json) | 0/24 | 0/24 | 0/24 |
| 国家通用手语 · 抽帧 | [Agent](runs/qwen3vl-csl-sparse-board-dev.json) | 0/24 | 0/24 | 0/24 |
