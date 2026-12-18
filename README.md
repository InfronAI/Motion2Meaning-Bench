# Motion2Meaning · 见意

看一段无声视频，能读出说话人的口型、认出一个手语词，或从笔杆的动作还原一条消息吗？同样是「猫」，口型、手语、无墨迹书写各提供了什么线索？

[原始设想](https://chatgpt.com/share/6b224c39-0404-83e8-8245-2530e3f6395a)的核心是同一条信息用三种方式独立表达。v0.3 把它做成了**三路认词、三路报数**，再分别测试普通话和英语唇读、国家通用手语、台湾手语、隔空操作手势及中文书写。**每段视频都是可单独运行的 [Harbor](https://github.com/harbor-framework/harbor) 任务**，模型只看本题视频。评测端将作答重新配对，检查它能否分清相近消息。

**v0.5 · 采集、验证与实验**　[本轮评估和下一步](reports/review-v0.5.md) · [试采操作单](docs/field.md) · [两系统等帧对照](reports/video.md) · [十字复验](reports/newwords.md) · [画面突变复核](reports/screen.md) · [号码抽样](reports/number-design.md)

正式评测沿用 720 题、81 份作业快照及原分数。新增诊断独立存放，不进榜。等帧测试中，两套四位量化模型的正序视频均为 **0/54 对**。工具图的整对成功全部来自合成书写。换字实验中，同样训练量的口型改善随人员与词表变化。[另组复验](reports/holdout.md)还发现单路上升时，两路同字共同命中可能下降。两项结果均需结合盲读或新材料复验。上轮的[项目评估](reports/review-v0.4.md)、[工具图和二选诊断](reports/core/tables.md)、[同词换人和换条件](reports/transfer.md)仍可单独复算。

**真人研究目前没有回收结果。** 从[核心题盲读与连续号码](docs/studies.md)开始。先收 108 段核心题的 324 次判断，同时准备 96 段连续号码开发试采。新研究可以分别选择[对阅读包随机设置间隔](reports/reading-order.md)和[按首零、重复和位置分层](docs/studies.md#另一种选择按难例分层)。核对授权、人员隔离和一镜录制后再启动开发盲读。另留 288 段测试与 300 段长消息计划。所有采集与回收页面仅供获准人员本地使用，详见[拍摄、验收、收件与争议复看](docs/field.md)。

![同一个词的三种表达与场景入口](docs/screens/scenes.png)

*图为评测过程中的界面。完整成绩见[测试集报告](reports/README.md)与[开发集分表](reports/development.md)。*

## 先看视频

发布目录中有七份单文件网页。无需启动模型或本机服务，下载后可用支持 H.264 的浏览器打开。这些网页含有参考答案，不分发给盲读者。

| 要核对的内容 | 离线文件 | 本机服务入口 |
| --- | --- | --- |
| 比较两套模型的 16 帧视频、工具图、白输入和逐步回答 | `matched.html` | [等帧对照](http://127.0.0.1:8765/#/data/matched) |
| 选择留出人员、训练分配，比较同字两种条件和等帧重训 | `newwords.html` | [新词复验](http://127.0.0.1:8765/#/data/newwords) |
| 旧 16 字按人、机位和条件联播 | `transfer.html` | [同词换人](http://127.0.0.1:8765/#/data/transfer) |
| 工具图、提示、换位与复用诊断 | `core.html` | [三路诊断](http://127.0.0.1:8765/#/data/probes) |
| 只看 16 词的三种表达，或只看普通话短句和台湾手语 | `three-ways.html`、`lip-and-tsl.html` | [评测场景](http://127.0.0.1:8765/#/scenes) |
| 全部正式任务、公开成绩和补充研究 | `Motion2Meaning.html` | [数据概览](http://127.0.0.1:8765/#/data) |

也可在项目根目录启动本机服务，跟踪本机 Harbor 作业。

```bash
uv sync --locked --python 3.12
.venv/bin/python -m m2m web
```

在[三路诊断](http://127.0.0.1:8765/#/data/probes)核对每个系统的输入和作答。打开 [评测场景](http://127.0.0.1:8765/#/scenes) 切换词或号码，在同一进度看口型、笔杆和手语。试试双选练习，或点进[任务浏览](http://127.0.0.1:8765/#/tasks)隐藏答案，逐帧比较两个词、两位手语者或两个机位。可以从[排行榜](http://127.0.0.1:8765/#/board/all)进入[实验记录](http://127.0.0.1:8765/#/runs)，核对输入、原始输出、验证器结果和失败原因。练习成绩不入榜。

本机界面使用 Python。重建等帧输入与导出相关页面还需 FFmpeg。浏览公开结果无需模型、Docker、Node.js 或 API 密钥。只想带走部分任务时，可使用 `.venv/bin/python -m m2m offline build/lip-and-tsl.html --family tasks-lip --family tasks-sign`，生成 80 道普通话短句和台湾手语的单文件版本。它面向评测和复核人员，包含答案。详见[界面指南](docs/webui.md)和[实测报告](reports/README.md)。

## 可直接运行的 720 题

[清单](reports/inventory.json)包含 196 道开发题、524 道测试题，共 360 对。按实际输入统计为 **176 段唇读、352 段手语、48 段操作手势、144 段合成书写**。同一信息的不同表达、机位和渲染分别计题。多个视角、拼接片段与重复表达之间存在相关性。

| 任务集 | dev | test | 视频与判分目标 |
| --- | ---: | ---: | --- |
| [三路认词](tasks-words) | 12 | 36 | 16 个词各有普通话单音节、合成书写、国家通用手语正面抽帧。固定词表，判词义 |
| [三路报数](tasks-digits) | 24 | 72 | 32 个号码各有普通话、合成书写、台湾手语。保留顺序和重复位，多位的口型与手语由单个数字拼接 |
| [普通话唇读](tasks-lip) | 16 | 32 | 真人连续说出短句。转录整句，提取动词 |
| [普通话口型辨音](tasks-syllables) | 24 | 24 | 12 个单字 × 4 人。声母、声调相同，韵母不同，换人测试 |
| [英语口令](tasks-grid) | 8 | 24 | GRID 六词口令。只改数字，检查动作、颜色、字母、数字 |
| [国家通用手语](tasks-csl) | 20 | 60 | 10 词 × 4 人 × 正面及左侧。原视频时序，跨手语者识词 |
| [国家通用手语 · 抽帧](tasks-csl-sparse) | 48 | 144 | 另 24 词 × 4 人 × 两机位。按原序回放，每张 0.4 秒 |
| [台湾手语 TSL](tasks-sign) | 8 | 24 | 32 个独立词条，译为中文词义 |
| [隔空手势](tasks-gesture) | 12 | 36 | 12 类非语言操作 × 4 人，判断动作和画面方向 |
| [标准书写](tasks) | 12 | 36 | 48 条合成中文消息，检查数量、时间、方向、否定、更正与地点 |
| [等时书写](tasks-controlled) | 12 | 36 | 同样 48 条消息，一对之内等时并共享位置、缩放和倾斜扰动 |

**素材边界**　320 题使用单段实拍视频，208 题使用实拍的有序图片，48 题拼接实拍数字，144 题使用合成笔杆。国家通用手语与台湾手语分别评测，均以词条为主。当前结果无法代表连续手语翻译能力。项目保留了独立的 [300 段真人长消息采集计划](docs/collection.md)，尚未采集，不计入这 720 题。原分享中的临时 ZIP 已无法从链接下载，题库与协议按正文重建。来源、许可、人员划分、配对限制及重建方法见[场景说明](docs/scenes.md)。

## 另做一次同词换人实验

[在本机查看](http://127.0.0.1:8765/#/data/transfer) · [复算方法与许可](docs/transfer.md) · [全量表格](reports/transfer.md)

固定 16 词和 8 对 A/B，按人员留出，考察普通话口型、无标记合成笔杆和国家通用手语。共 751 段，含 32 段原题和 719 段新增成片。首轮用 208 段建模和测试，新人员复验 207 段，再对词表完整者增加 192 段耳语、变速笔杆和手语侧视图。另给首轮人员补充 144 段训练片，用来测试改变训练条件的作用。每条改变后的输入都和原视频一一配对。联合分数会复用同一批人和片段。仅用于诊断，未并入 Harbor 任务或榜单。

[笔杆专项诊断](reports/ink.md)比较逐帧与按轨迹距离匹配，也测试仅给 120 个字的笔顺字典能还原多少合成句子。详见[运行方法](experiments/README.md#书写转录的事后对照)。

新增的[十字复验](docs/newwords.md)使用 358 段成片，在每折完全留出一位人员的所有字和条件，训练和测试字表相同。[另组复验](reports/holdout.md)另取 8 位没有参与这些识别器训练的表达者，新增 120 段口型与手语。两批成片互不复用，但都来自早期所用的语料与人员。另有[等帧、统一画布与位置对照](docs/video.md)，用于量化工具图与输入呈现方式对结果的影响。

## 用 Harbor 验证一个分集

在项目根目录使用 Python 3.12、Harbor 0.28.0、Docker Compose v2 和 BuildKit。检查和生成视频需主机安装 FFmpeg（含 libx264）与 ffprobe。没有 uv 时，可用 `python3.12 -m venv .venv` 后执行 `.venv/bin/python -m pip install harbor==0.28.0 pillow==11.3.0 httpx==0.29.0`。命令指定虚拟环境中的 CLI，避免同名程序。

```bash
.venv/bin/python -m m2m check tasks-lip/dev
.venv/bin/harbor run -p tasks-lip/dev -a oracle -n 1 -k 1 --job-name demo-lip
.venv/bin/python -m m2m report tasks-lip/dev jobs/demo-lip
.venv/bin/python -m m2m sanity --suite tasks-words/test
```

Oracle 复制参考答案，预期普通话开发集 16/16 题、8/8 对全对。每次换新作业名，保留 `jobs/` 下的锁文件、试验和验证产物。可用 `-a nop` 做空提交对照，或用 `-l 1` 做单题冒烟测试。只测一题会标记为不完整。Docker 下载困难时可使用[构建缓存脚本](scripts/prime-wheels.sh)。

每题内含 `instruction.md`、`task.toml`、`environment/{Dockerfile,input.mp4}`、`solution/` 和 `tests/`。只有题面和 `/app/input.mp4` 用于作答。将 UTF-8 JSON 写入 `/app/output/answer.json`。例如手语词条可答 `{"text":"今天","facts":{"词义":"今天"}}`。独立验证环境按标准化事实判 0 或 1。每个分集的 `index.jsonl` 供评测端汇总，含答案。公开库仅适合可复查的实验，保密评测需要独立留出集。

## 读懂实验

**首要指标是成对全对率**，要求同一对 A、B 的事实均正确。三路同时正确率检查同一信息在三种表达下能否都读懂。双视角全对率检查同一手语者表达同一词时两个机位能否都读懂。三者的分组不同。另报单题、目标字段、事实 F1 和适用于唇读与书写的转录指标。详见[评测协议](docs/protocol.md)。

| 赛道 | 输入及允许的辅助 | 本项目提供的复现方式 |
| --- | --- | --- |
| Native | 一次请求，直接给原 MP4 | `m2m.native:NativeVideo`、`m2m.agentic:AntigravityNative` |
| Agent | 可用工具提取图像、追踪笔杆或多轮沙箱交互分析视频 | `BoardAgent`、`TraceAgent`、`TraceExamples`、`m2m.agentic:SandboxReActAgent`、`AntigravityReAct` |
| Supervised | 允许学习对应开发集的已知类别，单独排序 | 跨人识别口型、手语词与操作手势的线性分类器 |

可先预览普通话短句、国家通用手语、台湾手语和隔空手势的开发集实验。下面的命令只列出 8 个独立作业、112 题次，无需下载模型。按[实验指南](experiments/README.md#在另一个终端执行)启动推理服务后去掉 `--dry-run` 即可按场景执行。

```bash
.venv/bin/python experiments/run.py --suite tasks-lip tasks-csl tasks-sign tasks-gesture \
  --agent native board --split dev --prefix pilot --dry-run
```

[本地复现](experiments/README.md)包含 Qwen3-VL 推理、从开发集训练分类器、在 Docker 中复验输入和归档作业的命令。Oracle、Nop 和模拟服务仅用于控制实验。[测试集报告](reports/README.md)和[开发集分表](reports/development.md)可逐行打开作业快照。各任务集、分集和赛道分别排名。榜单不对不同语言、词表与监督条件求总分。

### 从具体错误看成绩

以下链接直达本机 WebUI 的实验详情。报告中的原始快照支持离线复核。

| 场景 | 打开记录 | 可以核对什么 |
| --- | --- | --- |
| 普通话口型辨音 | [原片回答「妙」的 19 题](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99) | 只有两次命中，模型对所有有效题都给了同一个字 |
| 国家通用手语 | [对比两份「中间」的提交](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3) | 开发集监督模型分别用整段和分时段特征识别同一视频，检查同组的「东方」是否一起答对 |
| 台湾手语 | [「喝」和「喝水」](http://127.0.0.1:8765/#/runs/qwen3vl-sign-native-test/m2m-27025b4ad6004ca3) | 输入、原话与预先规定的别名如何对应 |
| 隔空手势 | [把格式示例从「右」换成「左」](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-dev) | 12 段开发视频在两套示例下都回答「右」，该对照单独列出 |

![手语词「中间」在两次实验中的原始提交和词义检查](docs/screens/compare.png)

## 复算与发布

```bash
.venv/bin/python -m m2m inventory
.venv/bin/python -m m2m leaderboard --published
.venv/bin/python -m m2m compare qwen3vl-trace-test qwen3vl-examples-test --published
.venv/bin/python -m m2m analyze qwen3vl-words-board-test --published
# 不用权重，重建附加诊断的请求、统计表和复用对照
.venv/bin/python scripts/verify_core.py
.venv/bin/python scripts/verify_transfer.py
.venv/bin/python scripts/verify_video.py
.venv/bin/python -m experiments.canvas_analysis
.venv/bin/python -m experiments.placement_analysis
.venv/bin/python -m experiments.screening --decode
.venv/bin/python -m experiments.number_design
.venv/bin/python -m experiments.reading_order
.venv/bin/python scripts/verify_newwords.py --refit
.venv/bin/python -m experiments.holdout --refit
.venv/bin/python -m experiments.holdout_overlap
# 从 751 段实验视频复算监督诊断，包含首轮拟合、选型、新人员和条件变化
.venv/bin/python scripts/verify_transfer.py --refit
.venv/bin/python -m experiments.ink_study verify
# 依据公开作业复算实测报告中的表格
.venv/bin/python -m m2m tables
.venv/bin/python -m m2m tables --split dev
.venv/bin/python -m m2m audit tasks-csl/test
# 完整解码 22 个分集，复查轨迹与固定答 A 对照
.venv/bin/python scripts/verify_media.py

# 使用 Docker 从公开视频重建并核对所有模型请求图，不需要模型权重
.venv/bin/python scripts/replay_media.py --published
.venv/bin/python -m m2m scene tasks-words build/words --packaged tasks-words
.venv/bin/python -m unittest discover -s tests -v
# 前端逻辑测试使用 Node.js 22.7+
node --test tests/ui.test.mjs
.venv/bin/python -m m2m offline build/Motion2Meaning.html
# 检验已打包文件和正式评测连续性，只需 Python 标准库
python3.12 scripts/verify_baseline.py --require-v05 build/v0.5/Motion2Meaning-Bench-v0.5.zip
```

在完整的 v0.5 目录中执行 `.venv/bin/python scripts/release.py` 可重新核对公开清单，并在 `build/v0.5/` 下输出项目 ZIP、七份单文件网页和 SHA-256 清单。网页与 ZIP 均含公开答案，仅供复核。发布包排除原始作业、个人采集材料、模型缓存和运行环境，包含开发集拟合的小型线性分类器。视频与图片按[各自来源许可](docs/scenes.md)署名并注明改动，另见[换人实验的采样与来源](docs/transfer.md)和[新增词表的来源](docs/newwords.md)。笔顺见[数据说明](data/strokes/README.md)，界面图标取自 [Lucide](m2m/webui/LICENSE-Lucide)。

[版本检查](scripts/verify_baseline.py)在打包时自动运行。它按路径重算压缩包内各文件的 SHA-256，与包内清单比对，再核对来自 v0.3 的 7,983 个固定文件及历史榜单。本版另核验来自 v0.4 的 8,757 个固定文件，包含前述 v0.3 文件、补充证据和完整历史榜单。新增的 532 份实验方案、媒体、来源、调用记录与结果单独计算摘要。仅检查原 v0.4 或 v0.3 压缩包时去掉 `--require-v05`。榜单只容许多出转录错误率、两项代码围栏恢复计数和置信区间，新增数值由榜单重算另行核实。这项检查用于发现版本漂移，与交付者身份认证无关。
