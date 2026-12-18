# 同词换人，再换条件

这项独立的监督实验追问一件事。一个系统在固定词表上把三种表达都读对后，换一个人、改一次笔杆节奏，或换一个手语机位，还能保留几次正确判断？

[看完整实测表](../reports/transfer.md) · [看原创性与局限](../reports/review-v0.4.md) · [启动本地页面](webui.md) · [进入同词换人](http://127.0.0.1:8765/#/data/transfer)

## 如何读页面

打开发布物 `transfer.html`，无需网络、模型或 FFmpeg。默认展示新的说话人与手语者、固定 16 类、分路处理。先看五个总数，再选一个人和一对词。每个字下方的数字是这组人员答对的路数。三段都命中才计一次三路全对。同一组人和变换还要把配对的另一个字也认对，才计一次六项全对。选择“同人换条件”后，可将“画面对照”从 A 与 B 改成某个词的原片和新片。播放进度按比例对齐，不能据此推断实际动作同步。

页面只给独立测试与复验中有完整 A/B 的 510 段实验片，另带正式认词任务和快照。训练集及失去另一侧的单条录像仍可通过下方索引追溯。地址栏保留筛选与人员，收藏链接可回到同一对。网页含答案，勿发给盲读者。

## 设计与计分

与[三路认词题](scenes.md)共用 16 个字和 8 个语义对。原题库按字划分。这里所有分集都学习或评测同一词表，按人划分。视频一次只输入一条。合成笔杆的编号对应几何变换。它们使用相同字形中线，不能当作独立书写者。不能把下面的实验片段加进正式任务数。

| 材料及方案 | 口型 | 笔杆 | 手语 | 片段数 | 用途 |
| --- | ---: | ---: | ---: | ---: | --- |
| [首轮开发](../experiments/transfer-protocol.md) | 32 | 32 | 32 | 96 | 每路每词两例 |
| [首轮测试](../data/transfer/index.jsonl) | 32 | 32 | 48 | 112 | 首次换人 |
| [新人员复验](../data/replication/index.jsonl) | 95 | 32 | 80 | 207 | 首轮后留出新人员 |
| [同人换条件](../data/conditions/index.jsonl) | 80 | 32 | 80 | 192 | 同词同人再测 |
| [事后补训](../data/adaptation/index.jsonl) | 64 | 0 | 80 | 144 | 只增加首轮人员的耳语和侧面手语 |
| 合计 | 303 | 128 | 320 | 751 | 其中 32 段引用原题库，新增 719 段成片 |

- [人员复验方案](../experiments/replication-protocol.md)记录了一项评分前修订。Fwml 第 79 条的普通发音标注为 e4，词表为“鹅 e2”。这一条不发布，也不猜测发音。主分析含词表完整的 5 位说话人、2 种笔杆、5 位手语者，共 192 段。敏感性分析把“鹅、驴”从所有人和表达中同时去掉，保留 6 位说话人，共 182 段，打分仍用原来的 16 类。两批有重叠。95 段全部有效口型另列单题。
- [同人换条件方案](../experiments/conditions-protocol.md)将平衡组逐条匹配到耳语、变速或左侧机位。保持词、人员、模型参数、嘴部窗口和笔杆几何变换。普通发音和耳语来自两次录制。抽查发现首轮 Fhy 与新增耳语 Mwq 部分下唇接近裁剪边界，可能影响定位。80 组手语中有 51 组两机位帧数不同，手语者 10 的“满”正面 15 张、侧面 51 张。变速笔杆保留所有采样点，180 帧总预算不变，额外重复只放在前或后三分之一。不能由此推断纯粹的发声方式或机位因果效应。
- 把 5 位说话人、2 个笔杆和 5 位手语者全部交叉得到 50 组，每词 50 组。三路分母为 16 × 50，成对为 8 × 50。三路命中可用每路命中该词的人数之积复核。六项必须先数各路有多少人同时认对 A 和 B，再将三个人数相乘。跨条件还要先求同一人在两个条件下的正确交集。将每路正确率相乘、把不同人分别认对的 A 和 B 合并，都会错。
- 对齐检验按语义维度在内部重排一整对词，保留 A/B 对应关系和所有人员。统计量是原组合命中数与重排均值之差。三路单独重排，常数分布不报告显著性。仅有 8 个内容对和少量可交换排列，人员组合高度重叠。逐人、逐对删除的变化为描述性结果。

## 分类器看到了什么

1. [首轮](../experiments/transfer.py)只在开发片训练每路 16 类的[岭回归](../m2m/motion.py)。时间金字塔按 1、2、4 段汇总运动，无序对照仅汇总整段。另用乱序、重复中帧和按帧数找最近开发样本作对照。乱序按帧数与序号的 SHA-256 确定，时间金字塔仍使用原训练顺序。
2. [人员复验](../experiments/replication.py)保留原模型。额外方法用首轮 208 段训练，再对未见人员测试。比较分路方法时以同训练量的时间金字塔为参照。首轮测试片已参与这些新模型拟合，不再作为这些模型的留出集。
3. [分路方法](../experiments/aligned.py)从像素估计口部，去掉两端静止帧，按 16 个时刻抽取 5 × 3 的亮度和色差，时间居中并归一化。比较两条序列时允许带宽 4 的动态时间规整，用训练样本间的平均代价缩放指数相似度，再作正则化线性求解。27 种设置只用首轮 64 段口型按说话人留一[选型](../experiments/lip_selection.py)。事后补做的[八种消融](../experiments/lip_ablation.py)单列。书写从灰度笔影估计接触，对归一化的笔尖位置与加权接触时序作模板匹配。手语直接用扩大训练的无序运动基线。
4. [条件复验](../experiments/conditions.py)检查与前一轮完全相同的模型摘要。比较原片与变体时逐条核对同一人员、同一词、A/B 侧与视频摘要。稳定正确和稳定答错分别报告。首要结果用 16 类中唯一最高分。辅助二选一在计分时才提供配对词，不改变模型。并列不给分。分数属于参考分类器，不能与多模态生成模型的 JSON 提交成绩合并。

## 补训比较的限制

[事后训练对照](../experiments/adaptation-protocol.md)用完全相同的 384 段留出片比较四种方法。第一项保留所有初始预测，第二项仅将[笔杆处理](../reports/ink.md)改为逐笔等弧长。第三项再将首轮人员的两类口型与两机位手语分别合训，推理时不给条件。第四项分别建模，允许推理时知道口型条件和机位。后两项增加 144 段首轮人员的材料，没有增加评测样本。网页仅在固定 16 词的新人员和同人换条件页提供这些方法。各项并非在未经查看的独立内容上确认的改进。

## 离线复算

项目根目录使用 Python 3.12，环境见[主说明](../README.md)。第一条命令不加载模型权重，不依赖网络或 FFmpeg。其余像素复算和媒体检查需 FFmpeg、ffprobe 与锁定版本的 Pillow。

```bash
.venv/bin/python scripts/verify_transfer.py
.venv/bin/python scripts/verify_transfer.py --refit
.venv/bin/python -m experiments.transfer_data
.venv/bin/python -m experiments.transfer_data --replication
.venv/bin/python -m experiments.transfer_data --altered
.venv/bin/python -m experiments.transfer_data --training
.venv/bin/python -m experiments.transfer_tables
.venv/bin/python -m m2m offline build/transfer.html --family tasks-words --open-transfer
```

`--refit` 从发布视频重做训练、留一选型和逐帧提取，逐条比较四批原始分数、事后消融、96 条播放轨迹。轨迹与真实渲染的接触状态逐帧核对，落笔位置容差为 2 像素。另可用 `python -m experiments.transfer predict 新文件.jsonl` 等命令输出独立结果，模块名分别为 `transfer`、`replication`、`conditions` 和 `adaptation`。使用各模块的 `score --input 新文件.jsonl` 计分。文件包含模型、协议和索引摘要。模型与评分代码一并发布，哈希不证明第三方独立盲测。

## 可选的来源级复核

[源文件清单](../experiments/transfer_sources.json)列出上游文件链接、大小、MD5 和隔离项 SHA-256。普通话使用 Jian Zhou 的 [An Audio-Visual Whisper Database in Chinese v2](https://zenodo.org/records/17424107)，选择 normal 和 whisper 的单音节，逐人固定窗口裁剪、去音轨并转 H.264。国家通用手语使用 Siyuan Jing 的 [NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3)，选 Pics 的 front、left 图片序列，按每张 0.4 秒重编码，无音轨。两套数据按 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 标明来源和改动，手语的授权记录另见 [DataCite](https://api.datacite.org/dois/10.6084/m9.figshare.27261843.v3) 与[机构说明](https://lise.lsnu.edu.cn/kxyj/dbxcg2.htm)。笔杆由 [Hanzi Writer Data 2.0.1 中线](../data/strokes/README.md)生成，见[文鼎公共授权书](../data/strokes/ARPHICPL.TXT)。

重建成片时，把清单内 20 个 ZIP、`gloss.csv` 和 `corpus.docx` 放在同一 `build/archives` 目录。手语的 Pics 和 Videos 压缩包可能同名，按文件编号选择 Pics。以下命令只读取指定成员，根据上游标注和项目中的逐文件 SHA-256 核对，原始文件不进发布包。已按同样路径解出文件的用户可以略过第一条命令。每条构建命令要求目标目录尚不存在。

```bash
.venv/bin/python scripts/transfer_sources.py build/originals --archives build/archives
.venv/bin/python scripts/transfer_sources.py build/originals
.venv/bin/python -m experiments.transfer_data --originals build/originals --output build/rebuilt-first
.venv/bin/python -m experiments.transfer_data --replication --originals build/originals --output build/rebuilt-people
.venv/bin/python -m experiments.transfer_data --altered --originals build/originals --output build/rebuilt-conditions
.venv/bin/python -m experiments.transfer_data --training --originals build/originals --output build/rebuilt-training
```

核对全部 304 份 TextGrid 和 320 组手语原图时包含隔离项。保留逐条 SHA-256 的 AVI、TextGrid 或有序图片在本机用于重建，不附带完整压缩包。此版本只取上游 ZIP 中选定字节范围并核对目标成员 CRC 与来源摘要，未把上游声明的全包 MD5 视为本机全量下载结果。重编码使用 FFmpeg 9.0.2 与 libx264，版本差异可能改变文件字节。首轮引用原库的 32 段要求逐字节一致。严格重放直接用发布成片。
