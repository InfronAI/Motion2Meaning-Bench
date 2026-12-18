# 三路盲读与连续报数试采

这两项研究分别回答“公开题人能否看懂”和“去掉片段复用后能否读出连续号码”。公开题的盲读结果、连续报数的真人录像目前均未收集。下列命令在项目根目录执行。生成命令只接受新目录。已有研究直接用相应的查询命令，保留首次生成的随机编号、划分与对照表。

**v0.5 推荐先读[试采操作单](field.md)**，从现有研究的 `panel.html` 或新采集的 `index.html` 开始。下文说明研究设计和兼容命令。`readers` 仅检查已有作答并计数，不验证分工表。正式回收应使用 `panel`，连续拍摄宜使用带原片摘要的 `field-kit`、`intake` 与 `verify-intake`。

## 先核对现有 108 段测试视频

```bash
.venv/bin/python -m m2m blind private/core-test --split test
.venv/bin/python -m m2m readers private/core-test
```

第一条命令生成 18 个独立 HTML 文件。认词 12 个目标、报数 24 个目标，每条消息分别有口型、合成书写和手语，每个组合默认生成 3 份独立乱序的阅读包，共需 324 次判断。若先调试流程，在另一个目录用 `--split dev`，该分集共 108 次判断。

可在首次生成时加 `--space-pairs`。三位读者仍各自作答，但三份页面的排题有联系，每对的两种先后都会出现，较长的包还拉开同对距离。工作台从实际页面顺序计算 `order.by_role`，按任务族、表达和录次显示发包前可核验的计数。每份包出现一次计一次，同对的三份包合计三次。独立乱序下三份都先列同侧是正常现象。更多说明见[顺序检查](../reports/reading-order.md)。

1. 组织者保管 `coordinator.json` 与 `responses/`。**只将一个角色对应的单份 HTML 提供给指定读者**。不要同时给出答案、别人的结果、项目离线演示页或题库。每个视频须由 3 个不同的人独立判断。分工核验要求同一人在一个任务族中只接触一份包，避免看过书写再判断口型。随机编号可隔离作答，不能核实身份或独立性。由组织者另行记录人员分工、语言背景与事前接触情况。
2. 口型读者需熟悉普通话。认词手语是国家通用手语正面抽帧，报数手语是台湾手语，两者各请相应的熟练使用者参与设计、盲读和解释，尤其需聋人手语使用者共同审核。合成书写读者需了解落笔标记。不要把手语和非语言手势混作同一任务。
3. 在浏览器本地打开。可重播、回看、标为无法辨认或记录异译与遮挡原因。认词提供与模型相同的 16 字词表。报数用连续阿拉伯数字，保留首零和重复位。没有分数反馈。页面不联网、不自动保存，下载结果后再关闭。备注里不要写姓名等个人信息。
4. 收到的 JSON 原样放入该研究的 `responses/`，再运行第二条命令。缺包只报进度。重交、漏题、陌生编号、格式错误均须先核对原件。资料包含受许可约束的影像，分享前核对[素材来源与用途](scenes.md)，转交时保留署名。项目已公开，知道测试集的人不宜参与，此流程不能保证真正的未见测试。

### 如何读结果

- `individual` 统计每路判断总数、命中、无法辨认、同一读者的完整 A/B 命中数，以及两个读者都给出可读答案时的相同数与可比数。无法辨认计入准确率分母，但两人都无法辨认不会被当作答案一致。这是原始一致率，未校正偶然一致。
- `majority` 要求至少 2 人给出同一可读值。没有多数意见的题计未命中。三路多数表决描述不同专长读者组成的小组，不能解释成一人同时精通三路。结果只用来检查可辨性，不与要求 JSON 的模型赛道并列排名。
- `pair_support` 进一步检查两侧是否由同一批人读对。固定一路、一个录次和一个内容对，数出同时读对 A、B 的读者。`histogram` 按 0、1、2、3 人依次列出对数。`per_side` 计两侧分别获得多数正确的对数。`same_readers` 要求至少两名相同的读者整对答对。长消息按整组规范化事实核对，弃答仍计未命中。
- `panel` 的 `analysis` 按任务族给出 `by_order`。原始命中数包含全部先列和后列判断。每条片段都在三份页面中排在同对另一侧之前或之后。只对两种顺序都有的片段计算各自先列和后列时的平均命中率，最后按片段等权平均。`delta_pp` 为后列减先列的百分点差。无可比片段时为 `null`。长消息按整组事实，弃答仍计未命中。
- `review` 保留未全票答对、有分歧或备注的任务及计数，不导出读者原文或身份。组织者可凭私有对照表查回备注。先按人为歧义、动作不清、语言异译、参考范围与采集错误分类，再决定是否修订新版本。不要按模型表现删题或追溯改分。

例如甲、乙读对 A，乙、丙读对 B。两侧都过半，却只有乙读对整对。`different_majorities` 列出这些对的两个任务号。三位读者各有两个对错判断，共 64 种可能。逐侧过半有 16 种，其中至少两人整对正确有 10 种，另外 6 种都和例子同型。[穷举测试](../tests/test_crossed.py)只检查规则。真实的对错模式不一定等概率。

`by_role` 按表达和录次区分阅读包，`by_mode` 在一路内汇总。`all_modes` 固定内容对和录次，要求每一路都满足对应条件。`all_takes` 再要求同一内容对的所有录次均满足。核对相同读者只在一路的一份录制中进行，不能把不同包中编号相同的读者当成同一人。核心题同题对照保留逐侧多数的 `pair_overlap`，另加要求同人整对正确的 `same_reader_overlap`。两种口径使用相同模型答案与完整分母。

## 新号码需要一次连续表达

公开报数题可以从同一分集的单数字素材找回拼接顺序，详见[来源复用实验](../reports/review-v0.4.md)。后续研究取消单数字模板、逐位拼接和合成书写。它与[300 段长消息计划](collection.md)分开，不能把两份计划的数量相加当作已采集题数。

```bash
.venv/bin/python -m m2m number-plan private/numbers
.venv/bin/python -m m2m number-audit private/numbers
.venv/bin/python -m m2m progress private/numbers --recordings private/numbers/recordings
.venv/bin/python -m m2m web --plan private/numbers --recordings private/numbers/recordings
```

| 分集 | 每层内容对 | 目标号码 | 每种表达 | 3 路合计 | 每路人员 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 开发 | 2 | 16 | 32 | 96 | 2 人各录 16 段 |
| 测试 | 6 | 48 | 96 | 288 | 另 2 人各录 48 段 |

按三位、四位与相邻换位、替换一位交叉为四层。号码由系统随机生成，64 个完整号码互异，并避开公开报数目录。数字本身可以重复，也能以零开头。默认方案从每一层的首位开始轮换变化位置，开发集每层只有两对，因此只会在前两位开始改变。数字频率、首零和重复位出现率没有强制配平。由组织者将 `numbers.sha256` 另存作冻结凭据，原目录中的摘要只能检查一致性。

`number-audit` 可在录制前再次运行。它核对号码摘要、消息、排期和 12 张实际 HTML 提示卡，按分集输出首零、任意重复位、相邻重复位的消息数和 0 至 9 各自出现的次数。每条号码只计一次。同一号码可同时有首零和重复。四层的 `first_difference` 数组从第一位开始，表示每个位置作为第一个变化位置的内容对数。结果不含完整号码，仍应与组织者的私有材料一起保管。程序不会改动计划。

### 另一种选择，按难例分层

新研究如果要在相同采集量下检查所有变化位置、首零和重复，可以在生成前选择下面的方案。两种方案择一，不覆盖已有计划，不看过分数再抽题。第一条只执行一次。把输出中的 `catalog_sha256` 单独保留，后续用 `M2M_CATALOG` 引用。

```bash
.venv/bin/python -m m2m number-plan private/numbers-balanced --balanced
.venv/bin/python -m m2m number-audit private/numbers-balanced --expected "${M2M_CATALOG:?}" --require-balanced
.venv/bin/python -m m2m field-kit private/numbers-balanced private/numbers-balanced-dev --split dev
.venv/bin/python -m m2m field-kit private/numbers-balanced private/numbers-balanced-dev --split dev --verify
```

分层方案在每个分集把数字总频次的极差控制为 1。开发 3 条、测试 9 条首零。每层的一半号码有一个重复位，其中一半相邻。测试还加入替换位置不涉及重复位的对照。跨不同内容对、与公开报数目录都不能共用连续三位。审核时单独统计跨分集的 `shared_triples`、与公开题的 `public_triples`，并从实际号码重算分层约束。两个选项可以分开用。只对照已保管的原计划摘要时省略 `--require-balanced`。

[3,072 份计划的模拟](../reports/number-design.md)显示重复和零的位置仍可能提示发生替换的位置。分层方案刻意增加某些难例。开发阶段集中改变重复位，测试还检查重复位不变的情形。不要直接把跨集变化归因于人员，也不要用它估计日常沟通时的错误率。

### 拍摄与复核

1. `cues/` 按模态、分集和拍摄角色提供 12 张离线提示卡。先分配含 `-dev-` 的 6 张，只交给对应拍摄人员。手机浏览器可翻页，按卡片上的 16 位编号保存 `.mp4`。卡片不调用摄像头，不含其他角色的提示。保持测试卡、全量工作表和目录私密，分开存放人员身份对应关系。
2. 先确认参与、保存、盲读和后续使用的范围。普通话逐位连续发音，真人用无墨笔从左到右写中文数字，台湾手语按使用者认可的自然方式表达。整条号码一镜到底，保留自然过渡和开头结尾，避免数字卡、镜面反字、字幕或有规律的背景提示。统一机位与拍摄设置，按角色随机化后的编号顺序拍摄。编码要求与[长消息试采](collection.md)相同。
3. 在 `review.csv` 中填写匿名 `participant`，确认同意、画面和含义后分别在 `consent`、`visual_ok`、`meaning_ok` 置 `yes`。每个角色固定一人，同一分集同一表达的两次需不同人，人员不得跨分集。进度检查只读计数和文件状态，不能判断视频是否剪辑、人与代号是否一致、手语是否自然或授权是否充分。
4. 开发集全部就绪后先打包，核对封装和可辨性，再决定是否录测试集。缺少素材时不要用复制、合成或空视频补齐。

```bash
.venv/bin/python -m m2m number-pack private/numbers private/pilot --recordings private/numbers/recordings --dev-only
.venv/bin/python -m m2m check private/pilot/dev --number-plan private/numbers
.venv/bin/python -m m2m audit private/pilot/dev
.venv/bin/python -m m2m blind private/pilot-readers --split dev --number-suite private/pilot/dev
.venv/bin/python -m m2m readers private/pilot-readers --number-suite private/pilot/dev
```

连续报数的盲读按表达、拍摄角色、读者分别生成 18 份 HTML，开发集每份 16 段、测试集每份 48 段。两名表达者录制相同的号码，应分配给不同盲读小组。开发集需 288 次判断，测试集需 864 次。只在已取得相应授权时交付文件。

```bash
.venv/bin/python -m m2m number-pack private/numbers private/continuous --recordings private/numbers/recordings
.venv/bin/python -m m2m check private/continuous/test --number-plan private/numbers
.venv/bin/python -m m2m audit private/continuous/test
.venv/bin/python -m m2m web --suite private/continuous --no-snapshots
```

完整打包需要所有录像和复核。若做测试盲读，将开发盲读命令中的目录替换为新的研究目录、`--split test` 和 `--number-suite private/continuous/test`。任务内有参考答案及可识别人物的画面，整套私有目录及原始作业均不得混入公开演示页或发布清单。联网模型端点另需核对授权范围。

### 试采的决策

盲读收齐后，`continuous.individual_by_take` 按每路的两位表达者分开计数，每位对应三位读者。每条录像先做多数表决，再在 `continuous.majority.paired_takes` 查看两组的交集。第一组取每一路的第一位表达者，第二组同理。组内的口型、书写、手语可以来自不同的人。`first_only` 与 `second_only` 是各自单独通过的数量。`neither` 表示两组都没通过，未必犯了相同错误。

| 判断 | 对每个目标需要正确的录像数 | 开发分母 | 测试分母 |
| --- | ---: | ---: | ---: |
| 一路同号两人均对 `by_mode.*.messages.both` | 2 | 16 | 48 |
| 一路两人各自答对 A 和 B `by_mode.*.pairs.both` | 4 | 8 | 24 |
| 同号两组三路均对 `three_way.both` | 6 | 16 | 48 |
| 同对两组三路均对 `all_cells.both` | 12 | 8 | 24 |

对完整的本地模型作业，可在运行详情中查看相同计数，或用下面两条命令。将作业名换为实际名称。`compare` 中的 `all_cells` 以同一内容对的 12 段全部正确为成功。此交集可能很稀少，须同时查看每路与两组各自的结果。人工盲读不进入模型作业或排序。

```bash
.venv/bin/python -m m2m analyze JOB_A --suite private/continuous/test --no-snapshots
.venv/bin/python -m m2m compare JOB_A JOB_B --suite private/continuous/test --no-snapshots
```

把一个内容对的两侧、三路和两次录制放在同一统计单元。每位表达者的准确率、不可辨认率和分歧名单需单列复查，检查同口型、手势习惯、号码长度和录制设备的影响。先决定一个主要二元结局，再用实测的模型分歧率估算独立内容对需求，见[样本量情景](../reports/core/planning.json)。新测试集只有 24 对，重复录制有助于考察跨人稳定性，不能把 288 段视为 288 个独立内容。正式比较应按试采结论冻结生成、审核和分析规则，保留不同人员、未公开内容的独立复现集。
