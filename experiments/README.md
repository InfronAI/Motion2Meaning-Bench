# 复现实验与核对输入

## v0.5 的补充实验

新增研究都与旧榜单分开。[号码抽样模拟](../reports/number-design.md)的 3,072 份计划和[阅读顺序检查](../reports/reading-order.md)的 86,016 组三份页面均未使用私人资料或真人回收。以下命令使用锁定的 Python 3.12 环境、FFmpeg 与 ffprobe，可在断网环境中执行，不加载生成模型。按本机算力为像素复算预留数分钟。

```bash
.venv/bin/python scripts/verify_video.py
.venv/bin/python -m experiments.canvas_analysis
.venv/bin/python -m experiments.placement_analysis
.venv/bin/python scripts/verify_newwords.py --refit
.venv/bin/python -m experiments.holdout --refit
.venv/bin/python -m experiments.holdout_overlap
.venv/bin/python -m experiments.screening --decode
.venv/bin/python -m experiments.number_design
.venv/bin/python -m experiments.reading_order
```

- [等帧视频、统一画布与平移](../docs/video.md)包含模型版本、解码约束、可选的 MLX 重跑和逐项原始记录。模型只接触公开题。自主回答与明确提供共同前缀的诊断分开统计。
- [十字与九字复验](../docs/newwords.md)包含逐人留出、同等数量训练、三路交集重排、人员替换、帧数与顺序对照。加 `--refit` 从原始发布成片重新计算所有类别分数。此处的数字是重新拟合或计分的次数。
- [另组人员复验](../reports/holdout.md)将同样的 482 个口型和手语配置用于另外 8 位表达者的 120 段材料，另算同字、两字与换条件的共同命中。复现需另保留原十字实验的逐类分数。
- [画面跳变复核](../reports/screen.md)在已知拼接与单原片上检查提示。另见[仅使用临时色卡的完整流程演练](../docs/field.md#仅演练流程)。实际试采与回收文件保留在私有目录。

## 原有 Harbor 实验

所有命令在仓库根目录执行。按[主说明](../README.md)准备虚拟环境、Harbor 与 Docker。仅复算归档答案时，执行 `.venv/bin/python -m m2m leaderboard --published` 即可。跨人的线性分类实验只用 Docker 和项目依赖，可直接看[监督基线](#监督基线)。

## 生成模型与输入

公开报告使用 [MLX 社区的 Qwen3-VL-2B-Instruct-4bit](https://huggingface.co/mlx-community/Qwen3-VL-2B-Instruct-4bit/tree/9c4f5209e57b31f4b9dfba735de3fb983739c9cc)，修订号为 `9c4f5209e57b31f4b9dfba735de3fb983739c9cc`。在 Apple Silicon 上用 Python 3.12.15、MLX 0.32.5、mlx-vlm 0.8.5 和 Transformers 5.27.1 执行。普通浏览与 Harbor 封装自检不需要 MLX。

| 赛道 | Harbor Agent | 实际发送的媒体 | 使用范围 |
| --- | --- | --- | --- |
| Native | `m2m.native:NativeVideo` | 完整的原始任务 MP4 | 全部 |
| Agent | `m2m.native:BoardAgent` | 16 帧拼图，笔杆题用像素提取的轨迹图 | 九个新增任务集 |
| Agent | `m2m.native:TraceAgent` | 轨迹图及通用题面 | 标准、等时书写 |
| Agent | `m2m.native:TraceExamples` | 同样的轨迹图和[8 条题库外示例及专用指令](../m2m/templates/trace-examples.txt) | 标准、等时书写 |

每题新建 Harbor 环境，各配置发一次无历史请求，服务检查视觉 tokens 非空。温度 0、随机种子 0、输出上限 256 tokens。模型原文直接交独立验证器，不修复 JSON 或字段。[题面转换](../m2m/prompts.py)、媒体和计算量都可能影响结果。拼图与原片、通用提示与示例提示之间的差值只用于描述这些配置。

- 新增任务的 Native 使用模型自带处理器，请求 8 fps、至多 32 帧。原有两套中文书写请求 2 fps、至多 32 帧。处理器可补齐末帧或调整抽样数。界面帧数由时间网格和时间补丁大小得出。抽帧版手语原片只有 2.5 fps，提高请求帧率无法补回动作细节。
- [拼图生成器](../m2m/storyboard.py)将完整序列分为 16 段，取各段中点。短于 16 帧时允许重复。等比缩放并填充到 224 × 168，每行 4 张，共 4 行，间隔 4 像素，生成 908 × 684 的调色板 PNG。
- [轨迹工具](../m2m/trace.py)用 FFmpeg 与 Pillow 在沙箱中识别橙色笔端，按时间连接落笔点。它利用了合成器的颜色标记。三路题仅书写分支使用轨迹图。

## 准备环境

按[主说明](../README.md)准备 Harbor 与 Docker。以下命令都在仓库根目录执行。模型使用独立环境，避免 MLX 与任务工具的依赖冲突。首次运行会下载约 1.8 GB 的公开模型文件，仓库与离线网页均不附权重。

```bash
uv venv --python 3.12 build/mlx
uv pip install --python build/mlx/bin/python -r experiments/mlx-requirements.txt
build/mlx/bin/python experiments/serve_mlx.py build/weights --download --check
build/mlx/bin/python experiments/serve_mlx.py build/weights --fps 8 --max-frames 32
```

第一条模型命令只下载并校验[清单](weights.sha256)中的 14 个文件。已有同版文件时省略 `--download`。如果本机已有 `build/mlx/` 与 `build/weights/`，可以直接执行 `build/mlx/bin/python experiments/serve_mlx.py build/weights --check` 复核文件并跳过环境准备。第二条命令在本机 `127.0.0.1:18721` 启动服务，推理时采用离线加载。服务只接受指定模型、一个用户轮次和一个内联 MP4 或 PNG，不访问外部推理 API。运行完成后可用 Ctrl+C 停止服务。

## 在另一个终端执行

可以一次指定多个任务集。举例来说，普通话短句、国家通用手语、台湾手语和隔空手势四个开发集合计 56 题，同时选择 Native 与 Agent 时是 8 个独立 Harbor 作业、112 题次。

```bash
.venv/bin/python experiments/run.py --suite tasks-lip tasks-csl tasks-sign tasks-gesture \
  --agent native board --split dev --prefix pilot --dry-run
```

`--dry-run` 只读索引并输出 JSON 计划，列出分集、Agent、题数和是否已有同名作业，不需要启动推理服务或 Docker。查看计划后，使用已就绪的模型服务，去掉 `--dry-run` 即可按顺序执行。若有参数不兼容或同名作业目录，会在第一个作业开始前停止。每个作业只覆盖一个场景、一个分集、一种输入，分开排名。

也可先试一个开发集，再跑完整场景。使用独立前缀可在 WebUI 同时看到复验结果与公开快照。

```bash
.venv/bin/python experiments/run.py --suite tasks-lip --agent native --split dev --concurrency 1 --prefix try
.venv/bin/python experiments/run.py --suite tasks-gesture --agent native board --prefix replay
.venv/bin/python -m m2m report tasks-gesture/test jobs/replay-gesture-native-test
```

下面预览全部九组新增任务。每个 Agent 默认分别跑 dev、test，固定 `-k 1`，默认作业内并发 2。九组合计 36 个作业、1,248 题次。每次重跑更换前缀。脚本清除子进程的 `M2M_API_KEY` 并连接本机指定端口。

```bash
.venv/bin/python experiments/run.py \
  --suite tasks-words tasks-digits tasks-lip tasks-syllables tasks-grid \
          tasks-csl tasks-csl-sparse tasks-sign tasks-gesture \
  --agent native board --prefix rerun --dry-run
```

要复现标准和等时书写的 288 题次，先停止 8 fps 服务，在服务终端用 `build/mlx/bin/python experiments/serve_mlx.py build/weights --fps 2 --max-frames 32` 启动。随后运行下列命令。

```bash
.venv/bin/python experiments/run.py --suite tasks --agent native trace examples --prefix replay
.venv/bin/python experiments/run.py --suite tasks-controlled --agent native trace examples --prefix replay
.venv/bin/python -m m2m report tasks/test jobs/replay-examples-test
.venv/bin/python -m m2m leaderboard --no-snapshots > build/local-results.json
```

[stop.yaml](stop.yaml) 仅将 Agent 容器空闲进程的退出宽限时间缩短为 1 秒。独立验证器沿用任务配置。Agent 运行预算为 300 秒，验证为 60 秒。审查时保留原始 `jobs/` 目录，使用 WebUI 或命令行报告检查提交文件、媒体与提示摘要、耗时和格式错误。发布实验的不同作业有重叠，本机模型服务串行处理请求。报告的 Agent 时长包含等待、容器内分析和文件传输，无法据此比较纯推理速度。电费和设备成本未计量。

## 格式示例对照

原始操作手势拼图实验有多次提交方向相同。为检查方向是否会随题面的 JSON 示例一起改变，固定 12 道开发题及 16 帧拼图，在示例描述和 `方向` 字段各将一个「右」改成「左」。预处理和模型参数保持相同，原作业并发 2，对照作业并发 1。只跑开发集，改写后的运行按 `control` 处理。

```bash
# 使用已有快照和已核验的请求图复算，无需模型或 Docker
.venv/bin/python -m m2m gesture-contrast

# 在原 8 fps 服务上另起作业，复现实验
.venv/bin/python experiments/run.py --suite tasks-gesture --agent board --split dev --prefix verify
.venv/bin/python experiments/run.py --suite tasks-gesture --agent example-left --split dev --concurrency 1 --prefix verify
```

第一条命令只读发布的两次开发集快照。它验证版次、任务和媒体摘要、推理记录、格式示例替换与两次提示词的摘要，按任务标识对齐。只有两次提交均合格且方向非空的题进入方向变化统计。核对[对照报告](../reports/gesture-example.json)中的 `changes` 和逐题 `rows`。复跑使用新前缀时可从实验记录或 `report` 检查两份新作业，发布快照不变。

## 接入其他模型、Linux/CUDA 服务与多轮沙箱 Agent

Native 需支持 `video_url` 数据 URL 的 Chat Completions 兼容服务，图像与多轮沙箱 Agent 需支持 `image_url`。[`serve_cuda.py`](serve_cuda.py) 可启动 PyTorch / Transformers 单轮本地服务。内置 MLX 和 PyTorch 服务仅接受一条用户消息和一份内联媒体，拒绝 `response_format`。HTTP 的 `--json-schema` 或多轮 `react` 须显式使用支持相应能力的 `--endpoint`。兼容端点是否执行 schema 约束取决于服务本身。CLI 方式 `--backend agy` 支持 `native`、`board` 与 `react`，会使用本机安装的工具和当前登录服务。

```bash
# 先用一段本地样本验证处理器，不加载模型权重
python experiments/serve_cuda.py --model Qwen/Qwen3-VL-2B-Instruct --video-backend pyav \
  --fps 8 --max-frames 32 --check-input "$(find tasks-digits/dev -name input.mp4 | head -1)"

# Linux/CUDA 本地服务示例，正式实验需另用 --revision 锁定模型
python experiments/serve_cuda.py --model Qwen/Qwen3-VL-2B-Instruct --video-backend pyav \
  --device cuda:0 --fps 8 --max-frames 32

# 使用任意兼容端点与多轮沙箱交互 Agent (SandboxReActAgent)
export M2M_ENDPOINT=http://127.0.0.1:8000/v1/chat/completions
.venv/bin/python experiments/run.py --suite tasks-gesture --agent react --split dev \
  --endpoint "$M2M_ENDPOINT" --model YOUR_MODEL --json-schema --prefix custom

# 使用隔离沙箱中的本机 agy CLI 执行原片直读或多轮沙箱交互
.venv/bin/python experiments/run.py --suite tasks-gesture --agent native react --split dev \
  --backend agy --model gemini-4-carbon-high --prefix agy-carbon
```

请使用独立的 PyTorch 环境。默认 `--video-backend processor` 交给 [Transformers 视频处理器](https://huggingface.co/docs/transformers/en/main_classes/video_processor)选择解码器，可能需要 TorchCodec。显式选择 `pyav` 时，先调用处理器的采样函数，带原始帧号和时间信息一次解码，禁用二次抽样。入口检查视觉像素、对应 token 和时间网格。报告的是网格对应的帧数，可能包含处理器补齐的帧。其他架构的处理器若不提供相应接口，先用 `--check-input` 排查，不要假定不同模型实际读到了相同帧。

本次在 CPU 上用 PyTorch 2.16.0、torchvision 0.29.2、Transformers 5.27.1 和 av 19.1.0 对本地 Qwen3-VL 处理器做了 MP4、PNG 预检。CUDA 权重加载、生成结果和显存需求有待在实际 GPU 上验证。推理还需安装与设备匹配的 PyTorch 和 accelerate。不要在评测主环境中直接切换这些库。

v0.4 将单轮 CLI 超时作为错误处理，不自动再次提交。多轮交互最多 3 次模型调用，包括格式纠正。每个成功试验记录适配器调用摘要，见[请求证据](../docs/protocol.md#请求证据)。不要把适配器次数解读为提供商计费次数。

自定义 Agent 由评测方核对主机端代码和访问范围。沙箱默认断网，提供 Python、FFmpeg 和 Pillow。另用模型、联网安装或改资源时，记录版本、网络策略、预算及外部费用并分别报告。

## 监督基线

[线性分类器](../m2m/motion.py)仅学习各自开发集。国家通用手语原片用 20 条学 10 个词，抽帧用 48 条学 24 个词，隔空手势用 12 条学 12 种动作。这三组的开发集各有 1 名表达人，测试集各有另外 3 人。普通话口型辨音用 2 人的 24 条学 12 个字，测试时使用另外 2 人的 24 条。手语正面、左侧机位提供不同观察。该实验事先有类别和标签，单列 `supervised` 赛道。

每个视频解码全部帧，缩放到 48 × 48，取亮度和红色差分，在 6 × 6 与 12 × 12 网格中估计变化。非零特征块分别归一化。`pooled` 取各格随时间的标准差，共 360 维，帧顺序打乱后不变。`temporal` 额外将时间分为 2 段和 4 段，计算各段相对全片均值的有符号差，共 2,520 维。分别以 λ = 0.25 拟合多输出岭回归，权重乘 100,000 后取整，按最高得分类别提交。第一与第二名分差来自原始分类分数，不能当作概率。时间特征也改变维数和模型容量。

只复查发布版时，可在 Docker 中重新训练并比对冻结参数，再到无标签的沙箱重算预测并核对归档。省略 `--suite` 即处理全部四组。

```bash
.venv/bin/python experiments/ridge.py fit --suite tasks-gesture
.venv/bin/python experiments/ridge.py verify --suite tasks-gesture
```

独立重跑整个 Harbor 流程可用下列命令。`fit` 默认拒绝覆盖不同参数，排查差异时加 `--output build/inspect`。`run` 和 `verify` 始终读取 [data/classifiers](../data/classifiers) 中的冻结文件。`--variant pooled` 或 `--variant temporal` 可只跑一种。每道测试题只传本题视频、特征提取代码和对应参数。`verify` 读取归档，复跑后先执行 `archive`。

```bash
.venv/bin/python experiments/ridge.py run --suite tasks-gesture --prefix local- --concurrency 2
.venv/bin/python -m m2m archive local-ridge-gesture-pooled-test local-ridge-gesture-temporal-test
.venv/bin/python experiments/ridge.py verify --suite tasks-gesture --prefix local-
```

## 复查图像与归档

已下载发布包时，直接用快照重建当时交给模型的每张图。只需要 Docker 和题目包，不必下载模型或保留当初的 `jobs/`。命令先核对归档、提示词和已有 PNG，再从无声 MP4 重做预处理，逐图比较 SHA-256。`--published` 不写入输入目录。

```bash
# 抽查三路报数和操作手势，144 张图
.venv/bin/python scripts/replay_media.py --published --family tasks-digits --family tasks-gesture
# 复核完整发布包的 720 张图
.venv/bin/python scripts/replay_media.py --published
```

本机重新运行模型后，按作业目录重放并归档。

```bash
.venv/bin/python scripts/replay_media.py jobs/replay-gesture-board-dev jobs/replay-gesture-board-test
.venv/bin/python -m m2m archive replay-gesture-native-test replay-gesture-board-test --output build/review
```

重放脚本在同一 Docker 依赖环境内重做拼图或像素追踪，仅把与请求记录 SHA-256 相同的 PNG 写入 `reports/inputs/`。不同平台或 PNG 编码器可能让图像字节不同。校验失败时不展示为实际模型输入。归档保留复算所需的运行信息与模型回答，不带原始日志、环境变量、完整命令行或模型参数。默认写入 `reports/runs/`，公开前核查回答与数据授权范围。

## 三路诊断的复算与重跑

这里是 v0.4 的本地诊断。正式实验仍使用上述 Harbor 协议。诊断直接调用单机推理函数，评估脚本持有公开索引，只向模型传入一个匿名媒体文件和提示。运行时没有 Harbor 的独立验证与隔离。原始输出和汇总放在 [reports/core](../reports/core/tables.md)，与正式作业分开。使用仓库内的 Python 3.12 环境、FFmpeg 和 Pillow 即可复算，无需模型、Apple 硬件、GPU 或网络。

```bash
.venv/bin/python scripts/verify_core.py
.venv/bin/python -m experiments.analyze_core test
.venv/bin/python -m experiments.analyze_core test --model intern
.venv/bin/python -m experiments.choice test
.venv/bin/python -m experiments.reuse
.venv/bin/python -m experiments.planning
.venv/bin/python -m experiments.core_tables
```

第一条命令重建每个输入与提示，检查摘要、记录顺序、模型修订、帧数、token 和输出格式，复算指标和表格，再从视频解码亮度序列。它可以发现给定记录与当前代码、归档和统计之间的不一致，不能验证历史上是谁操作了推理机。每个汇总 JSON 对应同名 JSONL，`raw_sha256` 绑定原始文件。提示词可按 `prompt_sha256` 在汇总中查找。二选一还保存两个候选、字母 token 编号与首步分数。数据变动需连同生成脚本和报告一并审核。

### 重跑本地模型

在 Apple Silicon 上按前面的步骤准备 `build/mlx` 和 Qwen 权重即可。运行这些命令无需启动 HTTP 服务。两个附加模型的文件、修订与 SHA-256 见[权重清单](panel_weights.json)。首次运行对应模型时在 `experiments.panel` 命令末尾加 `--download`，后续离线运行去掉这个参数。重跑使用新目录，每条命令拒绝覆盖已有 JSONL。建议串行运行以限制内存占用。

```bash
mkdir -p build/replication
for split in dev test; do
  build/mlx/bin/python -m experiments.core_probe "$split" "build/replication/$split.jsonl"
  .venv/bin/python -m experiments.analyze_core "$split" --input "build/replication/$split.jsonl" > "build/replication/$split.json"
  for model in intern smol; do
    build/mlx/bin/python -m experiments.panel "$model" "$split" "build/replication/$model-$split.jsonl"
    .venv/bin/python -m experiments.analyze_core "$split" --model "$model" --input "build/replication/$model-$split.jsonl" > "build/replication/$model-$split.json"
  done
  build/mlx/bin/python -m experiments.choice "$split" --record "build/replication/choice-$split.jsonl"
  .venv/bin/python -m experiments.choice "$split" --input "build/replication/choice-$split.jsonl" > "build/replication/choice-$split.json"
done
```

调用耗时写入每一行，重跑文件的 SHA-256 自然不同。比较时先按模型、分集、题号、条件及选项顺序对齐，再比较媒体与提示摘要、模型修订、回答、指标和首步分数。不同系统库、芯片或并发可能改变浮点结果，保留差异与失败记录，不挑有利运行。

### 输入和解码

| 条件 | 模型看到什么 | 输出规则 |
| --- | --- | --- |
| `native`、`board` | 既有 Qwen 原片或工具图作业 | 按归档原文严格计分，无新推理 |
| `video-json` | 同一 MP4 与原片提示，8 fps，最多 32 帧 | 受限候选树 |
| `board-json` | 同一张 4×4 时序拼图或重建书写图，与工具提示 | 受限候选树 |
| `blank-json` | 统一 908×684 白图，保留各路提示 | 受限候选树 |
| `middle-json` | 将拼图第 9 格复制至全部 16 格 | 受限候选树 |
| `shuffle-json` | 拼图内 16 格按种子 20261218 的固定排列重排 | 受限候选树 |
| `board-text` | 同一工具图，缩短提示，要求只答内容 | 去除首尾空白后严格匹配单字或一至四位中文数字 |
| 二选一 | 同一对的两个候选各排两次，分别给出工具图、白图和乱序图 | 只允许 A 或 B，见[固定设计](choice-protocol.md) |

仅 Qwen 跑原片、只答内容、重复帧、乱序及二选一。其他两款图文系统仅跑工具图和白图约束。书写原图是重建笔迹，不能按 16 格拆开，所以不做乱序和重复帧。乱序和重复帧沿用原图的时间顺序说明，不能把差值完全归因于动作顺序。白图是一种无内容视觉输入，仍有图像 token。它与轨迹图的尺寸可能不同。

受限解码按各自分词器将全部允许的完整 JSON 编成前缀树，每一步贪心选择仍能通向合法答案的 token。认词允许 16 个公开字。号码包含零开头和重复位的 1 到 4 位全部 11,110 种可能，未按单题位数或所属分集删减。转录与事实强制一致。它同时改变了答案空间、长度、字段依赖和分词路径，不能视为仅修复 JSON。二选一额外使用配对参考信息，须单列。

`multi_digit` 与 `relaxed_all_lengths` 属于看过部分输出后增加的描述性检查，规则见[计数表](../reports/core/tables.md)。`at_generation_cap` 记录达到生成上限的请求数，达到上限本身不能证明句子被截断。

## 同词换人和配对条件复验

[实验说明与来源核对](../docs/transfer.md)列出 751 段视频的分组、来源和处理方法。[逐项报告](../reports/transfer.md)同时给出分人、分词、配对、整对重排及换条件后的正确交集。运行 `python scripts/verify_transfer.py` 可离线复核。加 `--refit` 可从成片重做选型、全部训练与预测。实验使用独立的索引和结果，不能将首轮测试和已用首轮测试标签训练的分类器组合报分。

## 无标记书写的像素对照

两个试验集沿用标准书写的 48 条消息与 24 组 A/B，均取消橙色提示。第二个同时匹配组内帧数且共用几何变换。它们不增加独立内容，也不进入发布榜单。准备 FFmpeg、ffprobe 后可生成所有视频、对照页和[全帧压力测试](../reports/pen-stress.json)。

```bash
.venv/bin/python -m m2m synth build/plain-pen --kinematic
.venv/bin/python -m m2m synth build/equal-pen --kinematic --controlled
.venv/bin/python -m m2m audit build/equal-pen/test
.venv/bin/python -m experiments.writing_lab build/plain-pen build/equal-pen build/writing.html
.venv/bin/python -m experiments.pen_stress build/equal-pen > build/pen-stress.json
```

最后一条命令逐帧核对渲染轨迹，默认跑完整开发集与测试集。可先用 `--split dev`。编码器或 Pillow 版本不同可能影响视频摘要和临界像素。网页、Harbor 的 `TraceAgent` 和 `scripts/replay_media.py` 默认沿用固定阈值算法。需要复测本地作业时，使用 `.venv/bin/python scripts/replay_media.py --suite build/equal-pen jobs/JOB`。实验校准版本可用 `.venv/bin/python m2m/kinematics.py input.mp4 trace.png --adaptive` 单独调用，无须题面或参考文字。

[实验](pen_stress.py)对解码后的 640 × 360 灰度帧依次做七种处理。所有变换均直接来自原帧。镜像时同时反射参考横坐标。校准版本估计纸面与笔杆的亮度，按轮廓的上下位置识别镜像，按轮廓缩短程度补偿笔尖位置。开发集用于检查灰度范围、轮廓和阴影间隔。参数在测试前固定。阴影被抹平时，算法将缺少测量证据的帧记为无接触。

| 测试条件 | 固定阈值定位成功 | 校准定位成功 | 校准误报 / 漏报 |
| --- | ---: | ---: | ---: |
| 原灰度 | 14,746 | 14,743 | 0 / 1 |
| 水平镜像 | 0 | 14,743 | 0 / 1 |
| 变暗 · 0.65 × 灰度 | 14,747 | 14,743 | 0 / 1 |
| 低对比度 · 0.6 × 灰度 + 80 | 20 | 14,744 | 0 / 0 |
| 水平镜像及低对比度 | 670 | 14,744 | 0 / 0 |
| 双线性缩到 160 × 90 再放大 | 0 | 14,404 | 79 / 2 |
| 大于 150 的灰度全部置为 245 | 14,747 | 0 | 0 / 14,747 |

定位成功要求在真实落笔帧检出接触且距离不超过 2 像素，分母固定为 14,747。另有 9,793 个抬笔帧可发生误报。原算法在最后一种条件下将这 9,793 帧全部误判为落笔，故必须同时看误报。抹平亮部还影响纸面纹理，不能把差异全部归因于阴影。校准在干净条件下少定位对 3 帧。固定渲染器上的高度相关帧不能当作独立样本，也不能据此外推到真实手持书写。

## 书写转录的事后对照

[实测表](../reports/ink.md)和[设计说明](ink-protocol.md)展示两种实验。等弧长单字识别只用首轮 64 个笔杆样本学习。整句解码器知道本项目的 120 个单字中线和渲染尺度，用动态规划联合决定字界和字形，不给候选句。只衡量文字转录。已经见过失败记录后增加的单帧插值使用独立开关。它只适用于合成器中停笔和抬笔有明确时间差的情况。

```bash
# 从发布的像素测量复算，无需生成视频
.venv/bin/python -m experiments.ink_study verify
.venv/bin/python -m experiments.ink_study tables
# 单条合成视频，输出文字和补帧序号。无标记笔杆使用 --unmarked，事后插值另加 --bridge
.venv/bin/python -m experiments.ink tasks/dev/m2m-035be8bc56e31570/environment/input.mp4
# 使用前一节生成的无标记数据，从实际像素核对 64 段训练、64 段评测与 192 段整句
.venv/bin/python -m experiments.ink_study verify --pixels build/plain-pen build/equal-pen
# 另存像素测量并重算
.venv/bin/python -m experiments.ink_study capture build/plain-pen build/equal-pen build/ink-points.json.gz
.venv/bin/python -m experiments.ink_study score --input build/ink-points.json.gz
```

`reports/ink-points.json.gz` 只补充首轮 64 段和两个无标记版本的 96 段接触序列。其余来自 `reports/trajectories.json.gz` 与 `reports/transfer-trajectories.json.gz`。按帧索引保留十分之一像素的测量，不输入真实轨迹。若 FFmpeg 和编码器构建不同，新生成视频的 SHA-256 可能不同。静态复算和由原料重编码是两种检查。
