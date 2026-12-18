# 场景、语料和人员划分

v0.3 的九组新任务将可溯源的无声材料封装为 624 道独立 Harbor 题。另有两个版本的合成书写，各 48 题。每题仅交付一个视频。配对、跨表达和跨视角结果都在推理完成后由评测方计算。

## 同一信息的三种表达

| 例子 | 口型 | 书写 | 手语 | 判分 |
| --- | --- | --- | --- | --- |
| [猫、鸟](../data/scenes/tasks-words.jsonl) | 真人说一个普通话音节 | 合成笔杆写一个字 | 国家通用手语正面抽帧 | 从相同的 16 个候选词中判断词义 |
| [一五、五一](../data/scenes/tasks-digits.jsonl) | 按位拼接真人普通话数字 | 合成笔杆逐字写中文数字 | 按位拼接台湾手语数字 | 还原号码，保留次序和重复位 |

**三路认词**共有 16 组，每组 3 题，包含动物、动作、性质、感受和物质等。单音节口型缺少上下文，多个字可能难以仅凭可见动作区分。固定词表全程相同。开发集使用猫、鸟、满、软，测试集使用鹅、驴、扔、举、摸、玩、热、晕、木、银、美、乱。每个目标字只在一个分集出现。笔顺、词典词条和单音节发音以同一参考字对齐，三路的表达人和原始时长可以不同。

**三路报数**共有 32 组，每组 3 题。8 组为单个数字，另 24 组为二至三位组合，含调序、替换和重复。开发集使用 1、5，测试集使用 2、4、6、7、8、9。同一分集内复用单个数字片段，保留每段原始边界。48 条多位口型与手语视频能测试顺序恢复，片段之间没有自然连读和连续手势过渡。请勿把它们当作独立采集的 48 条真人连续号码。

![跨表达对照](screens/words.png)

## 唇读

- [普通话短句](../data/scenes/tasks-lip.jsonl)有 24 个短句，每句 2 位说话人。每个 A/B 对在同一说话人内比较，例如「孙英开飞机」与「小宝逮老鼠」。主要动词分别为「开」「逮」，主语和宾语也有变化。答题要求转录整句，事实分只看主要动词。可将动词成绩和转录错误率并列分析。
- [普通话口型辨音](../data/scenes/tasks-syllables.jsonl)有 6 对、12 个字，每字 4 人各说一次。眯／蒙、门／谋、灭／妙、李／柳、农／能、绕／肉各对的声母和声调相同，韵母不同。原始 `TextGrid` 逐条核对带调拼音。每题只见一个视频，题面列出完整的固定 12 字及读音。开发集与测试集词表一致，按说话人划分。每人 12 题统一使用同一裁剪框。口型仍有歧义，测试的是限定词表下的单音节识别。
- [英语 GRID 口令](../data/scenes/tasks-grid.jsonl)有 16 对，例如 `bin blue at l six now` 和 `bin blue at l three now`。一对仅数字词改变，两个视频来自不同说话人。测试动作、颜色、字母、数字四项事实，同时比较六词转录。说话人不同使视觉差异不限于数字词。

![普通话唇读任务](screens/lip.png)

## 手语词义与操作手势

手语是自然语言。这里按语种识别词义，隔空操作则按动作和方向识别指令。任务只涉及视频表达的内容，不标注或推断出镜者的听力、言语能力或身份。

- [国家通用手语视频](../data/scenes/tasks-csl.jsonl)选择 10 个词，同一词由 4 位手语者在正面和左侧机位表达，共 80 题。保留原视频的帧数和帧率，74 条 50 fps，6 条 25 fps。隔行素材按每个源帧输出一帧去交错。每路都保留脸、上身和双手所在空间。
- [国家通用手语抽帧](../data/scenes/tasks-csl-sparse.jsonl)用另外 24 个词，例如今天与昨天、图书馆与体育馆、篮球与足球。4 人 × 2 机位，共 192 题。原材料是 8 至 41 张有序图片，每幅 256 × 256，按每幅 0.4 秒播放。三路认词中的 16 条手语同样使用这种抽帧，各有 12 至 22 张图。播放时长由编码设定，无法推断真实动作速度。两组双视角题的词汇、时序和画面大小均有差异，不能据此估计抽帧的独立影响。
- 两组双视角题均用同一词表跨人测试。先分别评测各机位，再统计同一词、同一人两机位同时正确的比例。配对指标评估同一人、同一机位的两个不同词。词义相对或同类的词，其动作可能有多处差异。
- [台湾手语（TSL）](../data/scenes/tasks-sign.jsonl)选用 32 个独立词条，包括来与离开、以前与以后等。按词条与给定同义表达判分。来源没有可验证的逐人划分，不能据此报告跨人泛化。
- [隔空操作](../data/scenes/tasks-gesture.jsonl)明确区分手掌滑动、双指滑动、平掌升降和推拉。左右上下以观看者画面为准，靠近与远离以镜头为准。12 种有效组合各由 4 位参与者演示。A/B 在同一人内改变操作方向，测试时换人。该任务面向人机交互，独立于手语理解。

在[「写作」的任务页](http://127.0.0.1:8765/#/tasks/m2m-40e735b042111db6)点“不同手语者”，可按相对进度并排播放同一机位的三位手语者。动作起止时刻可能不同。

![国家通用手语「写作」的跨手语者对照](screens/sign.png)

![隔空操作手势](screens/gesture.png)

国家通用手语与台湾手语分别报告。词义匹配可能遗漏可接受的译法。此版本尚未评测自然对话、连续手语语法、面部非手部标记的独立贡献或自由翻译质量。面向真实使用场景的扩展需要聋人手语使用者参与设计、翻译和复核，见[采集方案](collection.md)。

## 素材清单和划分

[素材表](../data/scenes/assets.json)的 528 个条目各有 SHA-256，与[题面配方](../data/scenes)的 `clips` 一一关联。每个独立来源有且仅有一次单独呈现。多位数字另按顺序复用本分集的单个数字。普通话、GRID、国家通用手语和操作手势按上游参与者编号全局核对，覆盖三路题与单模态题。两个手语视频机位、两个版本的书写和同词异人视频不宜作为互相独立的语言样本。

| 独立来源 | 数量 | 开发集编号 | 测试集编号 |
| --- | ---: | --- | --- |
| 普通话 | 120 | Fhy、Mdyf | Fdx、Mccy |
| GRID | 32 | s1、s4 | s16、s17、s2、s3 |
| 国家通用手语，视频 | 80 | 04 | 01、02、03 |
| 国家通用手语，有序图片 | 208 | 04 | 01、02、03 |
| 台湾手语 | 40 | 按词条分开 | 无法验证手语者是否重合 |
| 操作手势 | 48 | User1 | User3、User4、User9 |

编号只在对应语料内有意义。图片素材的一条记录对应一套有序图片。`python -m m2m inventory` 核对源摘要、来源署名、分集复用、已知人员划分、任务指纹、解码帧率及[审计记录](../reports/audit)。`python scripts/verify_media.py` 实际解码所有成片，逐项对照报告及书写轨迹缓存。见[完整统计](../reports/inventory.json)。

## 来源、许可和改动

[来源表](../data/scenes/collections.json)汇总作者、许可与加工说明。每个新增任务的 `solution/SOURCES.md` 及任务详情提供具体条目链接和改动。发布中所有视频均为去音轨、字幕轨、容器标记等信息后的无声 H.264 文件，原始压缩包不随项目发布。

1. Jian Zhou，Anhui University，2025，[An Audio-Visual Whisper Database in Chinese, v2](https://zenodo.org/records/17424107)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。选取 normal 条件，固定裁取口部，480 × 320、30 fps。短句、单音节与数字共 120 条。原始 AVI 标头的帧数有时大于实际可解码帧数，清单以完整解码结果为准。
2. Martin Cooke、Jon Barker、Stuart Cunningham、Xu Shao，2006，[The Grid Audio-Visual Speech Corpus](https://zenodo.org/records/3625687)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。依据词级对齐选择句对，固定裁取嘴部，缩放到 480 × 320、25 fps。
3. Siyuan Jing，Leshan Normal University，2025，[NationalCSL-DP v3](https://doi.org/10.6084/m9.figshare.27261843.v3)。许可依据[乐山师范学院实验室发布说明](https://lise.lsnu.edu.cn/kxyj/dbxcg2.htm)所列 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。[文件编号与上游摘要](../data/scenes/national.json)区分 Videos 和 Pics 压缩包。视频去交错后缩放至 640 × 360，图片按原顺序保留 256 × 256。词义来自 `gloss.csv`，去除义项编号。
4. 吳家瑜、林亞秀，啟妍有限公司建檔，國家文化記憶庫，[台灣手語拾遺示例](https://tcmb.culture.tw/zh-tw/detail?id=657959&indexCode=Culture_Media)。所选各条目标示 [CC BY 3.0 TW](https://creativecommons.org/licenses/by/3.0/tw/) +，见[各词条的原页链接](../data/scenes/assets.json)。保留完整动作与显示比例，480 × 360。源片约 29.97 fps，保留每个解码帧，以 30 fps 编码。8 条数字用于三路报数。
5. Simone Porcu、Alessandro Floris、Luigi Atzori，2025，[Dataset for Dynamic Hand Gesture Recognition Systems](https://zenodo.org/records/16040322)，[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)。保留主要动作和少量起止余量，640 × 360、30 fps。方向标签按本项目画面定义。
6. 合成笔杆使用 [Hanzi Writer Data 2.0.1 中的笔顺](../data/strokes/README.md)，适用 [Arphic Public License](../data/strokes/ARPHICPL.TXT)。成片不显示累计字迹，笔端颜色指示落笔和抬笔。

## 从任务或源文件重建

使用空的新输出目录。以下命令在项目根目录执行。`--packaged` 核对并复用一整套已发布 MP4，根据配方重建任务，无需重新下载原始语料。

```bash
.venv/bin/python -m m2m scene tasks-csl build/csl-copy --packaged tasks-csl
.venv/bin/python -m m2m check build/csl-copy/dev
.venv/bin/python -m m2m audit build/csl-copy/test
diff -qr tasks-csl build/csl-copy
```

若要从上游素材复验，先列出本地归档所需的相对路径。按上述来源获取相应文件，置于 `build/archives/` 下。国家通用手语的压缩包按文件编号命名，避免同名压缩包冲突。台湾手语的来源为独立视频，需按列出的路径放入 `build/originals/`。提取工具仅读取本地文件，核验选中条目的摘要。`--split dev` 可仅检查开发材料，完整重建需要两个分集。

```bash
.venv/bin/python scripts/sources.py --suite tasks-csl
.venv/bin/python scripts/sources.py --suite tasks-csl --archives build/archives --originals build/originals
.venv/bin/python -m m2m scene tasks-csl build/csl-from-source --originals build/originals
diff -qr tasks-csl build/csl-from-source
```

[编译器](../m2m/compile_scenes.py)在渲染前核对全部所需原片，图片组按从 00001 开始的文件序号将每张图的 SHA-256 原始摘要拼接后再取 SHA-256。生成后拒绝重复视频。项目的两种路径均已在 FFmpeg 9.0.2、libx264 环境下逐文件比对。重新编码的字节可能因工具版本或平台而变动，成片摘要随之变化。需要严格复现发布版时使用 `--packaged`。

原有两个合成集另用下列命令生成。修改题库、配方、规范化规则、生成器或编码器后，需为新版本重新生成索引、审计与实验记录，避免沿用旧指纹。

```bash
.venv/bin/python -m m2m synth build/standard
.venv/bin/python -m m2m synth build/matched --controlled
.venv/bin/python -m m2m check build/matched/test --pairs data/pairs.jsonl
```
