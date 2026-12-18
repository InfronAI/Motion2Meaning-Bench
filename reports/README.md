# Motion2Meaning v0.3 实验报告

v0.5 补充研究见[本轮结论](review-v0.5.md)、[两系统等帧对照](video.md)、[统一画布与位置](../docs/video.md)、[换字复验](newwords.md)、[换字后再换人](holdout.md)、[接缝提示](screen.md)、[号码抽样模拟](number-design.md)及[阅读顺序检查](reading-order.md)。这些研究的调用和组合不进入下表。暂无真人盲读或连续录制的试采成绩。

[全部场景](http://127.0.0.1:8765/#/board/all) · [逐次实验](http://127.0.0.1:8765/#/runs) · [开发集分表](development.md) · [排行榜 JSON](leaderboard.json) · [书写专项](writing.md) · [复现实验](../experiments/README.md)

本页记录 v0.3 的 Harbor 结果。v0.4 的[独立评估](review-v0.4.md)和[未入榜诊断](core/tables.md)沿用这些原始分数。另见[同词换人和条件复验](transfer.md)，仅用于比较固定词表、人员及不同呈现条件下的判断。

**已完成全部公开作业。** 生成模型 1,536 题次，单列的开发集监督基线 528 题次，另有 25 个对照作业。Oracle 已通过 720/720 道独立 Harbor 任务。

22 个分集、56 项有效成绩、48 个分榜。每次作业中各题独立执行一次。72 道书写测试题来自两组相同语义的 36 条消息，详见[书写专项](writing.md)。

## 测试集结果

每格为正确数或有效数除以该项全部样本数。**成对全对**要求同一对 A、B 各自的完整事实都正确。**目标命中**只看被考察的字段，例如手势方向。格式无效按零分计，分母不变。任务名称链接本地分榜，输入列链接原始作业快照。开发集结果见[分表](development.md)或[本地开发榜](http://127.0.0.1:8765/#/board/all?split=dev)。

| 测试集 | 输入 | 成对全对 | 单题全对 | 目标命中 | 格式有效 |
| --- | --- | ---: | ---: | ---: | ---: |
| [三路认词](http://127.0.0.1:8765/#/board?suite=6ea70eda5ae5&track=all&metric=pair) | [Native](runs/qwen3vl-words-native-test.json) | 0/18 | 2/36 | 2/36 | 24/36 |
| [三路认词](http://127.0.0.1:8765/#/board?suite=6ea70eda5ae5&track=all&metric=pair) | [Agent](runs/qwen3vl-words-board-test.json) | 3/18 | 9/36 | 9/36 | 9/36 |
| [三路报数](http://127.0.0.1:8765/#/board?suite=8a400dcfc41b&track=all&metric=pair) | [Native](runs/qwen3vl-digits-native-test.json) | 0/36 | 1/72 | 1/72 | 67/72 |
| [三路报数](http://127.0.0.1:8765/#/board?suite=8a400dcfc41b&track=all&metric=pair) | [Agent](runs/qwen3vl-digits-board-test.json) | 11/36 | 24/72 | 24/72 | 48/72 |
| [普通话唇读](http://127.0.0.1:8765/#/board?suite=eaa23b00c21c&track=all&metric=pair) | [Native](runs/qwen3vl-lip-native-test.json) | 0/16 | 0/32 | 0/32 | 17/32 |
| [普通话唇读](http://127.0.0.1:8765/#/board?suite=eaa23b00c21c&track=all&metric=pair) | [Agent](runs/qwen3vl-lip-board-test.json) | 0/16 | 0/32 | 0/32 | 0/32 |
| [普通话口型辨音](http://127.0.0.1:8765/#/board?suite=0542af7c3a69&track=all&metric=pair) | [Native](runs/qwen3vl-syllables-native-test.json) | 0/12 | 2/24 | 2/24 | 19/24 |
| [普通话口型辨音](http://127.0.0.1:8765/#/board?suite=0542af7c3a69&track=all&metric=pair) | [Agent](runs/qwen3vl-syllables-board-test.json) | 0/12 | 0/24 | 0/24 | 0/24 |
| [英语口令](http://127.0.0.1:8765/#/board?suite=2c11f312dea0&track=all&metric=pair) | [Native](runs/qwen3vl-grid-native-test.json) | 0/12 | 0/24 | 3/24 | 15/24 |
| [英语口令](http://127.0.0.1:8765/#/board?suite=2c11f312dea0&track=all&metric=pair) | [Agent](runs/qwen3vl-grid-board-test.json) | 0/12 | 0/24 | 2/24 | 6/24 |
| [国家通用手语](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair) | [Native](runs/qwen3vl-csl-native-test.json) | 0/30 | 0/60 | 0/60 | 30/60 |
| [国家通用手语](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-board-test.json) | 0/30 | 0/60 | 0/60 | 0/60 |
| [国家通用手语 · 抽帧](http://127.0.0.1:8765/#/board?suite=64e382c8f485&track=all&metric=pair) | [Native](runs/qwen3vl-csl-sparse-native-test.json) | 0/72 | 0/144 | 0/144 | 132/144 |
| [国家通用手语 · 抽帧](http://127.0.0.1:8765/#/board?suite=64e382c8f485&track=all&metric=pair) | [Agent](runs/qwen3vl-csl-sparse-board-test.json) | 0/72 | 0/144 | 0/144 | 36/144 |
| [台湾手语](http://127.0.0.1:8765/#/board?suite=39429355ed34&track=all&metric=pair) | [Native](runs/qwen3vl-sign-native-test.json) | 0/12 | 1/24 | 1/24 | 23/24 |
| [台湾手语](http://127.0.0.1:8765/#/board?suite=39429355ed34&track=all&metric=pair) | [Agent](runs/qwen3vl-sign-board-test.json) | 0/12 | 0/24 | 0/24 | 18/24 |
| [隔空手势](http://127.0.0.1:8765/#/board?suite=b8c16ab28747&track=all&metric=pair) | [Native](runs/qwen3vl-gesture-native-test.json) | 1/18 | 5/36 | 10/36 | 31/36 |
| [隔空手势](http://127.0.0.1:8765/#/board?suite=b8c16ab28747&track=all&metric=pair) | [Agent](runs/qwen3vl-gesture-board-test.json) | 0/18 | 2/36 | 5/36 | 31/36 |

所有生成实验使用同一份 [Qwen3-VL-2B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit/tree/9c4f5209e57b31f4b9dfba735de3fb983739c9cc) 权重和 MLX-VLM 0.8.5。Native 接收一段无声 MP4，本表按每秒 8 帧采样、最多 32 帧。Agent 收到本题视频的 4 × 4 拼图，在合成书写题上收到由像素恢复的轨迹图。两个条件的提示词和视觉输入均有区别。两种独立书写任务延续原 2 fps 与轨迹图配置，见[单独分表](writing.md#测试集)。

## 一个意思，三种表达

| 测试集 | 方法 | 口型 | 书写 | 手语 | 三路全对 |
| --- | --- | ---: | ---: | ---: | ---: |
| 三路认词 | [Native](runs/qwen3vl-words-native-test.json) | 1/12 | 1/12 | 0/12 | 0/12 |
| 三路认词 | [Agent](runs/qwen3vl-words-board-test.json) | 0/12 | 9/12 | 0/12 | 0/12 |
| 三路报数 | [Native](runs/qwen3vl-digits-native-test.json) | 0/24 | 0/24 | 1/24 | 0/24 |
| 三路报数 | [Agent](runs/qwen3vl-digits-board-test.json) | 0/24 | 23/24 | 1/24 | 0/24 |

- 三路认词原片实验的 12 道书写题全部回答「玩」，恰好答对了[「玩」](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-2d46e190b273682a)。12 道口型题有 9 道答「热」，仅[「热」](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-4f02038fc243b57b)正确。12 道抽帧手语题的 `facts` 均为字符串，验证器要求对象。
- 三路认词 Agent 的 12 个书写字在 `text` 中都正确。正式只得 9 分，因为[「热」](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-0e75daff9c2fd5f2)、[「扔」](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-65b0214cbc19375b)、[「驴」](http://127.0.0.1:8765/#/runs/qwen3vl-words-board-test/m2m-d7d3542b5a761b38)的 `facts` 被写成字符串。12 道口型题的事实字段也写成了字符串，12 道手语题都使用了 Markdown 围栏。原始输出可在实验页复查。
- 三路报数的原片实验答对了台湾手语[「四」](http://127.0.0.1:8765/#/runs/qwen3vl-digits-native-test/m2m-f3787c7aa6b4d86a)。多位号码复用同一分集的单个数字素材，不能视为独立录制的自然连续数词。
- 三路报数 Agent 的 11 个全对 A/B 对全部来自书写。笔迹图只错了[「二」](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-5aaa2b39bb42a89d)，被读成「二八」。口型拼图的 [24 份输出](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-0e5f5a1ee34b792b?filter=output-limit)完全相同，重复生成数字至 256 tokens，均无法解析为 JSON。不能据此把 24 次失败全部解释为看错了口型。

## 唇读与转录

| 测试集 | 方法 | 转录全对 | CER | 有效答案 |
| --- | --- | ---: | ---: | ---: |
| 普通话唇读 | [Native](runs/qwen3vl-lip-native-test.json) | 0/32 | 155.2% | 17/32 |
| 普通话唇读 | [Agent](runs/qwen3vl-lip-board-test.json) | 0/32 | 100.0% | 0/32 |
| 普通话口型辨音 | [Native](runs/qwen3vl-syllables-native-test.json) | 2/24 | 91.7% | 19/24 |
| 普通话口型辨音 | [Agent](runs/qwen3vl-syllables-board-test.json) | 0/24 | 100.0% | 0/24 |
| 英语口令 | [Native](runs/qwen3vl-grid-native-test.json) | 0/24 | 141.6% | 15/24 |
| 英语口令 | [Agent](runs/qwen3vl-grid-board-test.json) | 0/24 | 115.2% | 6/24 |

CER 统计整段字符编辑距离。多写内容会产生插入错误，可能超过 100%。格式无效时转录计为全部删除。普通话短句 Agent 的 32 份 `facts` 都是字符串，故有效数为 0。英语口令原片的数字命中 3 道，但没有一道同时答对动作、颜色、字母和数字。格式遵循、转录和事实理解应结合查看。

普通话口型辨音的原片实验有 19 份格式有效的回答，[全部填「妙」](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99)。它命中的两题恰好是[第一位说话人](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-c4f486474ff6b8da)和[第二位说话人](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-0640f187f1a423b4)各说一次「妙」。拼图实验的 9 份回答带 Markdown 围栏，另外 15 份的 `facts` 违反了对象格式要求。[两次写对「李」](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-board-test/m2m-909d60db70af118b?filter=schema)只计入辅助文本诊断。

## 手语与视角

| 测试集 | 方法 | 正面 | 左侧 | 双视角全对 |
| --- | --- | ---: | ---: | ---: |
| 国家通用手语 | [Native](runs/qwen3vl-csl-native-test.json) | 0/30 | 0/30 | 0/30 |
| 国家通用手语 | [Agent](runs/qwen3vl-csl-board-test.json) | 0/30 | 0/30 | 0/30 |
| 国家通用手语 | [全片汇总](runs/ridge-csl-pooled-test.json) | 8/30 | 5/30 | 3/30 |
| 国家通用手语 | [分时段](runs/ridge-csl-temporal-test.json) | 11/30 | 8/30 | 5/30 |
| 国家通用手语 · 抽帧 | [Native](runs/qwen3vl-csl-sparse-native-test.json) | 0/72 | 0/72 | 0/72 |
| 国家通用手语 · 抽帧 | [Agent](runs/qwen3vl-csl-sparse-board-test.json) | 0/72 | 0/72 | 0/72 |
| 国家通用手语 · 抽帧 | [全片汇总](runs/ridge-csl-sparse-pooled-test.json) | 17/72 | 18/72 | 8/72 |
| 国家通用手语 · 抽帧 | [分时段](runs/ridge-csl-sparse-temporal-test.json) | 29/72 | 15/72 | 6/72 |

国家通用手语把同一人的两个机位分开提交。双视角全对按同一人和同一词配对，与同一人、同一机位下比较不同词的 A/B 指标独立。抽帧版使用另一组词，不能把分差直接归因于帧率。

原片模型在 60 道国家通用手语测试题中，30 份格式有效，词义命中 0 题。它把[「东方」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-native-test/m2m-3acecaa055c2a69a)和[「停止」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-native-test/m2m-b3a10d9b4e2c00ba)都答成了「女子在绿色背景前做手语动作」。识别出有人在打手语，仍未给出所表达的词。

同一批 60 题换为 16 帧拼图后，模型每次都把 `text` 原样复制成字符串 `facts`，60 份均格式无效。其中 26 次回答「请示」，15 次回答「你好」。例如它把[「借」答成「请示」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-board-test/m2m-02bdfba35788527b)，把[「出事」答成「你好」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-board-test/m2m-02d167a3f0a69308)。作为额外检查，逐题将原文与该词及预设别名比较，也没有一次匹配。正式计分仍严格依照提交格式。

对于另外 24 个抽帧词条，Native 的 144 份回答中有 132 份格式有效，词义命中仍为 0。在归一化后的 `facts` 中，[21 题只回答了「做手势」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-native-test/m2m-8ec49e8ed5033cca?filter=answer%2F%E5%81%9A%E6%89%8B%E5%8A%BF)，其中包括「今天」。72 对中有 61 对的两份回答均有效，50 对给了不同的词义，但这些回答都没有匹配参考词义。

这 144 题改用拼图后，108 份回答把 `facts` 写成了字符串。36 份有效回答里有 17 份填「请示」、15 份填「请」，例如[「篮球」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-board-test/m2m-211294afb479c811?filter=answer%2F%E8%AF%B7%E7%A4%BA)和[「足球」](http://127.0.0.1:8765/#/runs/qwen3vl-csl-sparse-board-test/m2m-25c7a25beb6aa4cc?filter=answer%2F%E8%AF%B7)。只有 4 对的两份提交均有效。

在台湾手语[「喝」](http://127.0.0.1:8765/#/runs/qwen3vl-sign-native-test/m2m-27025b4ad6004ca3)一题，原片实验回答「喝水」，按预先声明的中文译法归一化为「喝」。这批任务评估独立词条的中文词义。词条的中文别名覆盖有限，成绩不代表连续手语翻译能力。

## 利用开发集学习固定类别

同一线性分类器分别使用全片汇总特征、加入二段和四段时序特征的表示。每个场景只用本场景开发集标签拟合，测试时换人。类别集合已知，监督成绩单独排名。A/B 同答列为两次回答的目标值相同的对数除以两次都可比较的对数。

| 测试集 | 特征 | 单题全对 | 目标命中 | 成对全对 | 双视角全对 | A/B 同答 |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 普通话口型辨音 | [全片汇总](runs/ridge-syllables-pooled-test.json) | 1/24 | 1/24 | 0/12 | — | 3/12 |
| 普通话口型辨音 | [分时段](runs/ridge-syllables-temporal-test.json) | 2/24 | 2/24 | 0/12 | — | 3/12 |
| 国家通用手语 | [全片汇总](runs/ridge-csl-pooled-test.json) | 13/60 | 13/60 | 2/30 | 3/30 | 11/30 |
| 国家通用手语 | [分时段](runs/ridge-csl-temporal-test.json) | 19/60 | 19/60 | 1/30 | 5/30 | 7/30 |
| 国家通用手语 · 抽帧 | [全片汇总](runs/ridge-csl-sparse-pooled-test.json) | 35/144 | 35/144 | 5/72 | 8/72 | 8/72 |
| 国家通用手语 · 抽帧 | [分时段](runs/ridge-csl-sparse-temporal-test.json) | 44/144 | 44/144 | 6/72 | 6/72 | 6/72 |
| 隔空手势 | [全片汇总](runs/ridge-gesture-pooled-test.json) | 8/36 | 15/36 | 0/18 | — | 13/18 |
| 隔空手势 | [分时段](runs/ridge-gesture-temporal-test.json) | 12/36 | 24/36 | 1/18 | — | 2/18 |

国家通用手语原片的单题全对从 13/60 增至 19/60，双视角全对从 3/30 增至 5/30，但成对全对从 2/30 降至 1/30。分时段模型唯一同时认对的词对是[手语者 01 在左侧机位的「东方」与「中间」](http://127.0.0.1:8765/#/runs/ridge-csl-temporal-test/m2m-df12015e2514efb5?filter=pair%2Fboth)。同一人、同一对词，正面机位的[「中间」却被识别成了「公元」](http://127.0.0.1:8765/#/runs/ridge-csl-temporal-test/m2m-d9c402be43cc4f05)。也可[并排核对两种特征下的左侧机位提交](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3)。多认对几道单题，未必更能区分一对词。

抽帧手语的全片汇总模型答对 35/144 题。其中[「睡觉」](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-pooled-test/m2m-128f6942c9e70066?scope=by_target%2F%E7%9D%A1%E8%A7%89)在三位手语者和两个机位的 6 题中都答对了。同组的[「起床」](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-pooled-test/m2m-f963fbd6494dc1bf?scope=by_target%2F%E8%B5%B7%E5%BA%8A)只答对了手语者 03 的左侧视角。这一对词最终只有 1/6 组 A/B 全对。

分时段模型在抽帧手语中答对 44/144 题，成对全对从 5/72 升到 6/72，双视角全对却从 8/72 降到 6/72。按同一视频比较，正面机位有 16 题从错变对、4 题从对变错，左侧机位分别为 9 题和 12 题。例如[「北京」的 6 条记录](http://127.0.0.1:8765/#/runs/ridge-csl-sparse-temporal-test/m2m-59bcaca39923fcec?scope=by_target%2F%E5%8C%97%E4%BA%AC)中，正面三题都正确，左侧只认对了一题。在这批固定词表样本上，增加时序特征的收益随拍摄角度变化。

操作手势从全片汇总换为分时段后，方向命中从 15 题增加至 24 题。整题只从 8 题增加至 12 题，还有 12 道题方向正确、动作类别错误。即使方向判断改善，也很少同时识别出一对相反动作。

## 两项额外检查

### 格式示例会改变手势方向吗？

[手势拼图测试](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test/m2m-8e494d7772fb23e4?filter=pattern%2Fsame)有 31/36 份格式有效的作答，方向全部为「右」。14/18 对的方向可比较，其中 14 对同答。原题恰好用「右」作格式示例。

看完实验后，在 12 道开发题上将格式示例中的两个「右」换成「左」。[原作业](runs/qwen3vl-gesture-board-dev.json)与[对照作业](runs/qwen3vl-gesture-example-left-dev.json)的 12 张拼图逐题一致。8 份文字描述改变，12 份归一化事实全部保持原值，方向都为「右」。本次替换没有纠正固定作答。单次事后检查不足以定位原因。对照不入榜，见[逐题对照](gesture-example.json)和[重放说明](../experiments/README.md#格式示例对照)。

### 只比片长会怎样？

| 测试集 | 类别 | 均匀猜 | 只看时长 | 时长并列多解 |
| --- | ---: | ---: | ---: | ---: |
| 普通话口型辨音 | 12 | 8.3% | 6.2% | 4/24 |
| 国家通用手语 | 10 | 10.0% | 17.8% | 33/60 |
| 国家通用手语 · 抽帧 | 24 | 4.2% | 7.7% | 141/144 |
| 隔空手势 | 12 | 8.3% | 13.0% | 12/36 |

在共享词表的任务上查找片长最接近的开发题，多个不同类别并列时等概率选择，计算测试题预期全对率。均匀猜测在全类别间等概率选择。这项审计只使用标签和时长，不运行模型。原片手语的时长对照高于均匀猜测。能从时长获得线索，并不说明某个模型实际依赖时长。详见[方法和限制](../docs/protocol.md#视频时长对照)。

## 复核和适用范围

- 三路认词 Agent 的首次开发作业中，旧工具要求题面含有「合成」，有 4 道书写题在模型调用前失败。修正工具的识别条件后，从头重跑完整开发集。只收录修复后的完整运行。任务、输入和计分规则未改，首次失败作业未进入排名。
- [720 题清单](inventory.json)与[成片审计](audit)覆盖 104,071 帧、144 条合成笔迹。22 个分集分别模拟固定答 A，所有分集单题命中一半，成对命中为零。[早期对照](controls.json)还包括 300 条采集计划的模拟和书写作业，`dev-oracle.json` 与 `test-oracle.json` 仅覆盖标准书写。全部场景的核对依据见[作业快照](runs)。
- 评分取自 Harbor 0.28.0 独立验证器，并从原始答案复算。Oracle 直接提交参考答案，只检查封装。模型输入图按 [SHA-256](inputs) 保存。核验了 528 份不同的源文件，又从成片重建全部 720 张请求图，每张都与运行时摘要相同。8 个监督模型均用对应开发集重新训练，得到完全相同的参数文件，独立容器重算的 528 个预测和特征记录也全部一致。
- 所有模型在本机运行。不同作业在时间上有重叠，生成请求在本地服务排队。报告的执行时间包含等待、容器内处理和传输。未使用付费推理接口，未计设备和电力成本。
- 公开词表、同人多机位、合成轨迹及重复片段都会影响结果。模型可能接触过公开素材，未核查训练集重合。结果只描述这版公开小样本，在不同场景间不计算一个总分。

```bash
mkdir -p build
.venv/bin/python -m m2m leaderboard --published > build/recomputed.json
.venv/bin/python -m m2m tables > build/test-tables.md
.venv/bin/python -m m2m tables --split dev > build/dev-tables.md
.venv/bin/python -m m2m gesture-contrast > build/gesture-example.json
.venv/bin/python scripts/verify_media.py
.venv/bin/python scripts/replay_media.py --published
.venv/bin/python experiments/ridge.py verify
```
