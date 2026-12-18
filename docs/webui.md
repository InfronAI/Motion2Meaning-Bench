# Motion2Meaning WebUI

这是评测与数据复核界面，包含题面、参考答案和模型提交。请在评测方机器上使用，避免将页面、试验目录、答案或题目索引提供给参评 Agent。

## 等帧对照与新词复验

[等帧对照](http://127.0.0.1:8765/#/data/matched)对应 `matched.html`。先选分集、任务、表达方式和模型，再换输入。正序与乱序预览来自已核验的 16 帧 RGB，拖动可对照采样位置与原片帧号。白输入保留尺寸。上方主指标只随分集变化，下面的单题、整对与首次分歧计数会随筛选变化。报数选择合成笔杆可看统一画布、实心矩形和白图的追加实验。展开原始记录能看到各分支分数、输入摘要和是否提供了共同前缀。[计分与复算](video.md)

[新词复验](http://127.0.0.1:8765/#/data/newwords)对应 `newwords.html`。选择一个留出人员与字，联播两条件。选择等量混合时可逐一查看不同训练人员分配。页面把本次训练的逐类分数、所有留出折的平均命中、等帧重训与测试乱序、两种标注处理方式分别列出。切到[另组复验](../reports/holdout.md)可固定训练人员，选择共同的测试字与新的测试人员。分数表保留全部候选。在两路共用的计分范围内，点击一个字还可查看它对四项全对的贡献。[来源与实验设计](newwords.md)

```bash
.venv/bin/python -m m2m offline build/matched.html --family tasks-words --family tasks-digits --open-matched
.venv/bin/python -m m2m offline build/newwords.html --family tasks-words --open-newwords
```

本机在线查看等帧页和构建该离线文件需要 FFmpeg。首次打开要重建公开输入并核对记录，之后缓存检查结果。生成好的 HTML 已包含所需媒体，可在浏览器断网打开。上述入口要求对应公开任务的两个完整分集，不读取现场采集目录。采集、验收、盲读与争议复核使用[单独的私有页面](field.md)。

## 三路诊断

从[数据概览](http://127.0.0.1:8765/#/data)打开[三路诊断实验](http://127.0.0.1:8765/#/data/probes)，或直接打开 v0.4 的 `core.html`。该页只读取公开的认词和报数，绿色行标出每个模型的工具图约束条件。比较白图可检查固定输出。展开二选一可看交换选项次序后的结果。选择一题后可切到同一消息的其他表达、同一表达的另一侧，对照原片和工具图，预览重复中间帧、乱序和白图。表格保留逐题原文。这里展示答案，不用于盲读。

```bash
.venv/bin/python -m m2m offline build/core.html --family tasks-words --family tasks-digits --open-probes
```

完整作业的详情还会按无序事实对给出成对全对率的聚类区间，标识重复片段造成的跨对依赖，并在三路核心题上列出六题全对和整对重排诊断。只有一个合格系统的列表标作基线。解释与局限见[协议](protocol.md#交叉正确性)。

## 同词换人

从数据概览进入[同词换人](http://127.0.0.1:8765/#/data/transfer)或打开 `transfer.html`。同一组人和几何变换分别回答 A、B，每个词下面表示三路命中数。切换“同人换条件”，可在“画面对照”中选择同一词的原片与新片，观察普通发音与耳语、均匀与变速、正面与侧面。方法表按当前样本和候选重算展示。联合计数和实际人次见[实验说明](transfer.md)。仅同时打开公开认词的开发集、测试集和发布快照时显示，私有采集页面不会加载它。

```bash
.venv/bin/python -m m2m offline build/transfer.html --family tasks-words --open-transfer
```

## 启动

从项目根目录执行。需要 Python 3.12 和 [主说明](../README.md)中的依赖。在浏览器打开 [127.0.0.1:8765](http://127.0.0.1:8765/)。

```bash
uv sync --locked --python 3.12
.venv/bin/python -m m2m web
```

服务器只监听本机，默认读取公开的 11 个任务集、`jobs/` 和 `reports/runs/`。不依赖 Node、外部字体或 CDN。浏览已发布版本不需要 Docker 或模型服务。使用支持 H.264 的浏览器。按 Ctrl+C 结束，或加 `--port 8766` 指定其他端口。文中的本地链接基于默认端口和当前发布的题目。

| 入口 | 可做的事 |
| --- | --- |
| [评测场景](http://127.0.0.1:8765/#/scenes) | 换一个词或号码，联播口型、笔杆、手语。按模态浏览视频，试答一道题。 |
| [任务浏览](http://127.0.0.1:8765/#/tasks) | 搜索消息、短编号、事实或视频摘要，选择场景和分集，逐帧看视频，核对题面、来源、Harbor 配置和历次提交。 |
| [实验记录](http://127.0.0.1:8765/#/runs) | 查看并行时间线、模型输入、原始输出、字段差异、三路及双视角组合，定位单题。 |
| [排行榜](http://127.0.0.1:8765/#/board/all) | 跨场景查看不同方法，点击任务集进入分榜，切换指标、展开分组、对比实验、导出 CSV。 |
| [数据概览](http://127.0.0.1:8765/#/data) | 区分真实录制、抽帧、拼接与合成，检查分集、帧数、对照类型及另行试采的进度。 |

## 从视频开始

- **同一个词怎么表达？** 打开[三路认词](http://127.0.0.1:8765/#/scenes?demo=m2m-98e0a3a1fd1477be)，点播放看「鹅」的三种表达。切换到三路报数，选择两位或三位的号码，观察调序。可隐藏笔迹叠层，查看 Native 收到的原画面。点任一视频上方的标题进入单题。
- **手语动作变了，还是机位变了？** 打开[国家通用手语「借」](http://127.0.0.1:8765/#/tasks/m2m-f6cd1575e8610db6)的“同步对照”。先看 A/B，再切“双视角”，最后切“不同手语者”。双视角固定手语者和词，跨人对照固定机位和词。还可以看[有序图片「今天」](http://127.0.0.1:8765/#/tasks/m2m-8ec49e8ed5033cca)或[台湾手语「吃饭」](http://127.0.0.1:8765/#/tasks/m2m-99b04403a1c01f58)。
- **能分出来吗？** 选择[普通话口型辨音](http://127.0.0.1:8765/#/tasks/m2m-95a307d1b173c3d6)的「李／柳」，比较两位说话人的录制。也可直接打开[隐藏答案的操作手势题](http://127.0.0.1:8765/#/tasks/m2m-415a27f5950a0bcd?blind=1)判断方向。按观看者视角作答。
- **自己试一题**　从评测场景右上角选择“试答一题”。本地随机抽一组公开 A/B，播放其中一条，作答后揭晓并提供任务入口。可限定场景。计数保留到关闭本次窗口。二选一练习的提示和难度与正式题不同，结果不进入 Harbor 或排行榜。

![三路演示和场景导航](screens/scenes.png)

*场景入口截图拍摄于作业运行期间。各场景完成的实验数以[归档报告](../reports/README.md)为准。*

![单题浏览与来源说明](screens/tasks.png)

## 从排行榜到具体视频

在[全部场景](http://127.0.0.1:8765/#/board/all?split=test&metric=accuracy)中选择“单题全对率”或“成对全对率”。点结果进入对应实验，点任务集看该分集的独立榜单。改为“三路全对率”时只保留三路场景，改为“双视角全对率”时只保留两组国家通用手语。开发和测试分开，运行中的条目只显示进度。导出包含每个独立实验，名次按分集和赛道分别计算。

1. 在[国家通用手语测试集](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=pair)看 Native、Agent 和开发集监督的各项结果。打开分组下拉框，分别选拍摄角度、手语者，点某个色块看该组样本。双视角全对要求两个机位同时正确，无法再按机位拆分。例如[按手语者看双视角结果](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=all&metric=two_view&breakdown=by_signer)，整段汇总模型对手语者 03 有 2/10 个词在两机位都答对。点 20% 会筛出这位手语者的[20 次提交](http://127.0.0.1:8765/#/runs/ridge-csl-pooled-test/m2m-9721e7d82caab5fc?scope=by_signer%2F03)。
2. 在[三路报数实验](http://127.0.0.1:8765/#/runs/qwen3vl-digits-native-test)中展开联合记录，选任一号码，可进入单独的视频和模型提交。三路分别作答后再按消息对应。
3. 查看[手势原片实验](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-native-test)和[16 帧拼图实验](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test)的“字段与格式诊断”。分别筛选方向错误与动作错误，再看实际图像及提交。格式错误单列，防止把 JSON 结构问题误解为某个动作识别错误。

[跨场景榜单](http://127.0.0.1:8765/#/board/all?split=test&metric=accuracy)支持按指标切换。只想看手语时，可切到[双视角全对率](http://127.0.0.1:8765/#/board/all?split=test&metric=two_view)，点击成绩后展开“双视角联合复盘”，逐行查看同一人同一词的正面及左侧结果。

## 从榜单复查一条错误

1. 打开[标准书写测试集](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=all&metric=pair)。Agent 赛道中，`qwen3vl-examples-test` 的转录全对率为 100%，成对全对率为 7/18。
2. 点击“变化类型分解”中的时间色块。单题列表只显示这组 [6 条试验](http://127.0.0.1:8765/#/runs/qwen3vl-examples-test/m2m-39ecdeff88dc3e3a?scope=by_dimension%2Ftime)。可以再按“事实错误”筛选。
3. 展开“字段与格式诊断”。例如点击[地点多填的 8 条](http://127.0.0.1:8765/#/runs/qwen3vl-examples-test/m2m-53ea70cb8b617b4a?filter=field%2F%E5%9C%B0%E7%82%B9%2Fextra)，查看哪一个字段多报、哪个值错了。诊断数字覆盖本次作业，点击后会清除先前的样本分组限制。只有格式有效且保留了提交的题目会进入字段统计。一题可能有多个错误。
4. 点开“原始提交”和“模型提示词”。如果本次请求的图像、提示词能与记录中的 SHA-256 匹配，界面会展示对应内容。缺少匹配文件时只显示可核验的信息。执行时长和 token 数在“运行环境与消耗”附近。
5. 点“回看任务”，在“最小差异对”处选择“同步对照”。切到“同题不同版本”可以比较标准与等时渲染。返回“同题实验”可查看另一个 Agent 对该视频的回答。复制链接会保留任务或当前试验及筛选条件。

在“排行榜”里也可直接点“对比实验”。选择左、右两次运行，筛选只在其中一侧全对的样本，再点参考消息，便能并排看两份原始提交和归一化字段。切换 A 侧和 B 侧可检查错误是否随关键事实一起变化。复制对比链接能保留左右实验、筛选和当前样本。例如[比较 T04-B](http://127.0.0.1:8765/#/board?suite=c0a3f7ed5d81&track=agent&left=qwen3vl-examples-test&right=qwen3vl-matched-examples-test&filter=left&task=m2m-17974714bc451e18)。

如果服务记录了输出预算，可以筛选[输出达到上限的三路报数作答](http://127.0.0.1:8765/#/runs/qwen3vl-digits-board-test/m2m-0e5f5a1ee34b792b?filter=output-limit)。条件是有记录的输出 token 数恰好等于配置上限。仍按提交内容独立判分。达到这个数值本身不说明答案一定残缺。

### 逐词检查手语和唇读结果

在九组新增任务的完整模型实验中，展开“按参考词义复盘”。标题会随考察的字段变成“按参考方向复盘”“按参考号码复盘”等。每行把同一参考值的不同人、机位或表达方式汇总在一起，给出目标字段命中、误答、漏填和格式无效四种结果。常见误答列出最多三种归一化取值。点击参考值查看全部相关试验，点击数字只看对应结果。

也可按回答反查。以[普通话口型辨音的原片实验](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test)为例。点击表格上方的「妙」，即可看到[全部 19 份填了「妙」的回答](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-fd36d2417254a736?filter=answer%2F%E5%A6%99)，包括两次命中。点击「门」行的常见误答「妙」，会同时限定参考和回答，只保留[两位说话人说「门」却被识别成「妙」的记录](http://127.0.0.1:8765/#/runs/qwen3vl-syllables-native-test/m2m-d00bb5ddb3a1f1f1?filter=answer%2F%E5%A6%99&scope=by_target%2F%E9%97%A8)。上方最多显示五种回答，其余可在“试验筛选”中选择。格式错误和漏填不会作为回答计数。

例如[「鹅」的两次误答](http://127.0.0.1:8765/#/runs/qwen3vl-words-native-test/m2m-98e0a3a1fd1477be?filter=field%2F%E8%AF%8D%E4%B9%89%2Fwrong&scope=by_target%2F%E9%B9%85)只包含格式有效、词义错误的提交。切换到配对的「驴」会解除与另一个词不相容的筛选。目标字段的命中不保证所有事实都正确。

### 追查两次给出同一个答案的情况

在[操作手势测试记录](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test)展开“A/B 作答分析”。点[两题同答](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-test/m2m-8e494d7772fb23e4?filter=pattern%2Fsame)会同时筛出每对的两份回答。点“查看 B 侧提交”跳到另一题，“两题同答”的筛选会保留。目标值相同指两次提交中被考察的字段取值相同。动作名、描述和整题结果仍可能有差异。

在[操作手势开发集](http://127.0.0.1:8765/#/runs/qwen3vl-gesture-board-dev)展开“格式示例对照”。同一题的两列分别使用写着「右」和「左」的示例。两次模型输入核验通过后才能看到这张表。点任一方向可查看对应的拼图、提示词和提交。改动示例的作业只用于对照。

标准书写的分榜和单题时间线截图保留在[书写专项](../reports/writing.md#书写分榜与单题复盘)中。

例如[手语词「中间」的两份提交](http://127.0.0.1:8765/#/board?suite=c2144bb8eebb&track=supervised&left=ridge-csl-pooled-test&right=ridge-csl-temporal-test&filter=right&task=m2m-456e0bf9a9b526e3)。只汇总整段动作的分类器把它认成「主动」。分时段统计后识别为「中间」。切到 A 侧看「东方」，可以检查这对词是否一起识别正确。

![同一条消息在两次运行中的原始回答与逐字段对照](screens/compare.png)

## 看懂播放器

- 单题中的书写轨迹由 MP4 像素提取。切回“原始视频”可看没有累计笔迹的画面。口型、手语和操作手势只播放自身视频。手语抽帧的显示时长按每幅 0.4 秒设定。
- “按秒”用最长视频作时钟，短片播放完保留末帧。步进按最高帧率，25 fps 与 50 fps 的视频会每两步对齐一帧。两个帧数不同的片段可能等时，例如[这一对](http://127.0.0.1:8765/#/tasks/m2m-85ded629d9395708)均为 3.84 秒。
- “按进度”让各片按相同时间比例播放，按帧数最多的一路步进。它方便比较长短不同的手势、口型和书写，不保证语义事件同时发生。每路帧号按原片计算。浏览器可能有少量解码误差，暂停后统一定位。
- 本地导入的真人视频若缺少帧信息，可按秒播放。变帧率素材的帧号按平均帧率近似估算。
- 单片播放支持空格暂停与恢复、左右方向键逐帧移动、0.25× 到 4× 调速。按 `/` 聚焦目录搜索，按 Esc 关闭弹窗。移动端用“目录”展开侧栏。眼睛按钮仅隐藏当前任务的参考信息，不能当作保密机制。
- 在隐藏状态复制的[任务链接](http://127.0.0.1:8765/#/tasks/m2m-3422d47c54a19202?blind=1)会保留 `blind=1`，打开时先显示原片。链接仅在接收方拥有同一套数据并启动本机服务时可用。

![双片同步对照](screens/sync.png)

## 实时数据、快照与导出

页面可见时约每 8 秒更新本地作业。运行状态由 Harbor 的任务锁、试验结果、提交与验证文件推断。并行时间线按已结束试验的实际时间排列，横向重叠代表并发。进度条按题目排列，可以逐个点击。阶段间的留白包含未单独计时的等待或环境清理。手动刷新还会重新读取任务索引和摘要。没有结束时间的中断作业可能仍显示为进行中，需查本地 Harbor 日志。

```bash
# 只看指定分集和本地作业，也可以重复传入 --suite
.venv/bin/python -m m2m web --suite tasks/test --jobs jobs --no-snapshots

# 导出已结束的公开题库作业
.venv/bin/python -m m2m archive my-test-job --output build/review

# 用已发布快照重算，排除本机新增的实验
mkdir -p build
.venv/bin/python -m m2m leaderboard --published > build/leaderboard.json

# 将九个新增场景的实测表格导出为 Markdown
.venv/bin/python -m m2m tables > build/test-tables.md
.venv/bin/python -m m2m tables --split dev > build/dev-tables.md

# 生成含 720 道公开题与归档实验的单文件版，附加的同词换人研究另用 --open-transfer
.venv/bin/python -m m2m offline build/Motion2Meaning.html

# 只带 16 个词的三种表达，共 48 题
.venv/bin/python -m m2m offline build/three-ways.html --family tasks-words

# 只带普通话短句和台湾手语，共 80 题
.venv/bin/python -m m2m offline build/lip-and-tsl.html --family tasks-lip --family tasks-sign

# 只看国家通用手语原片、抽帧和隔空手势，共 320 题
.venv/bin/python -m m2m offline build/sign-and-gesture.html --family tasks-csl --family tasks-csl-sparse --family tasks-gesture
```

大文件不方便传输时，可重复传入 `--family`，任务集名见[任务清单](../README.md#可直接运行的-720-题)。每个任务集保留 dev、test 两个完整分集及其归档实验，重复指定只打包一次。按场景导出的版本不带长句采集计划。

网页的“导出 JSON”供人工复核，含当前实验详情。“导出 CSV”使用当前榜单版本、分集、赛道和排序指标，分数为 0 到 1 的比例，CER 可以超过 1。未报告费用留空。命令行 `archive` 另外生成能复算的归档，默认写入 `reports/runs/`。本地同名作业优先显示，避免与同名快照重复计数。建议给自己的复现实验使用新名称。

离线 HTML 可直接双击，不读本机 `jobs/`、采集目录或未归档实验，也不支持自动刷新。请在发布前核查公开快照中的回答内容。只在本机查看采集进度时使用 [采集指南](collection.md) 的 `--plan` 与 `--recordings`。若主动通过 `--suite` 加载已打包的真人任务，界面会显示这些题目的视频和答案。

### 可选的离线浏览器验收

[原页面测试](../tests/browser.cjs)和[新实验页测试](../tests/labs.cjs)使用本机 Chrome 打开七份实际交付的 HTML。测试页面禁用网络，逐项检查播放、对照弹窗、筛选、抽帧、训练分配、跨页链接与窄屏。[采集页测试](../tests/field.cjs)只用临时目录和模拟摄像头，不需要真人数据。先按[发布说明](../README.md#复算与发布)生成文件。验收用的 Node.js 依赖与 Python 运行环境相互独立，普通浏览不需要安装。

```bash
npm install --prefix build/browser-tools --no-save playwright@1.62.1
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/browser.cjs build/v0.5
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/labs.cjs build/v0.5
NODE_PATH="$PWD/build/browser-tools/node_modules" node tests/field.cjs
```

本机服务启动后也可用同一脚本核验两个新页面。将上述 `tests/labs.cjs` 的最后一个参数换为 `http://127.0.0.1:8765` 即可。本机等帧页先核对 36 份归档文件的合并摘要，再按调用记录重算分数。打开样本时才解码原片并核验 16 帧 RGB。发布前的 `scripts/verify_video.py` 仍逐段重建全部输入，逐条比对页面使用的记录。

## 只用时长的对照

[数据概览](http://127.0.0.1:8765/#/data)显示四组跨人识别任务的时长对照。开发集片段中可能有多个答案与某一测试片段的时长同样接近，表中列出这种并列的测试题数。只看时长一栏使用并列答案等概率选择时的期望值。它与均匀猜测一起用于数据审计，不参与模型排名。算法见[评测协议](protocol.md#视频时长对照)。

## 排名审查

榜单只纳入同一任务版本、完整分集、单次采样、无重试、独立验证、能从保留提交复算的模型实验。Native 还核对每题一次原片请求与视频摘要。开发集监督核对训练集、算法与分类器指纹及输入信息。控制组、当前仍在运行的作业、部分运行和异常分别注明原因。模型回答格式无效会记零分，仍计入完整作业的分母。摘要不符、跨分集混跑或存在重复试验的记录会在顶部提示并跳过。

“对比实验”按消息、模态、轮次和 A/B 侧对齐。跨版本对比只允许参考文字及事实都相同的合成题集。跨赛道允许诊断，但名次互相独立。详见[评测协议](protocol.md)与[实际运行报告](../reports/README.md)。
