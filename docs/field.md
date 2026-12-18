# 试采操作单

这是一条离线工作流。启动浏览器页面不上传素材，不向读者发送邀请。组织者需要线下确认语言资格、自愿参与、保存期限、撤回方式、可访问者和用途。不得将身份表、同意材料、下载目录、私有页面或其视频加入公开仓库。录制许可、内部评阅、对外分发和向第三方模型提交需分别确认范围。

## 先选择工作

| 研究 | 交给拍摄者 | 交给读者 | 首先要回答的问题 |
| --- | --- | --- | --- |
| 核心题测试 | 使用已有 108 段，无需拍摄 | 18 包，共 324 次判断 | 人能否辨认同一内容，能否区分 A、B |
| 连续号码开发 | 6 个角色，96 段 | 18 包，共 288 次 | 首零、重复、换位是否能被不同组读者区分 |
| 连续号码测试 | 另 6 个角色，288 段 | 18 包，共 864 次 | 经开发验证的现象能否保留 |
| 长消息开发 | 9 个角色，84 段 | 27 包，共 252 次 | 目标字段可辨时，完整事实能否一起读出 |
| 长消息测试 | 另 6 个角色，216 段 | 18 包，共 648 次 | 在独立内容与人员上复验 |

表里是计划量。未获准或未回收的材料没有成绩。公开的实验页含答案，不能发给盲读者。下列命令在仓库根目录执行，使用 Python 3.12 的锁定环境，验收还需要 FFmpeg 与 ffprobe。已有目录不重新初始化。

## 1. 从已有公开题开始

新研究只执行一次前两行。已有分工表时只执行第三行刷新状态。读者只拿指派给自己的一个 HTML。组织者保管 `panel.html`、`coordinator.json`、`roster.csv` 和 `responses/`。

```bash
.venv/bin/python -m m2m blind private/core-test --split test
.venv/bin/python -m m2m panel private/core-test --init --desk
.venv/bin/python -m m2m panel private/core-test --desk
```

**发包前选定阅读顺序。** 上面使用独立乱序。如果希望同一对的三份页面覆盖两种先后，且尽量减少同对相邻，可用下方命令建立单独的研究。后续把核心题目录统一换为 `private/core-test-spaced`。两种排法都只需 18 份包、324 次判断。只发其中一套，不能合并答卷或根据回收成绩重新排题。已有研究请保留原目录、分工和页面。

```bash
.venv/bin/python -m m2m blind private/core-test-spaced --split test --space-pairs
.venv/bin/python -m m2m panel private/core-test-spaced --init --desk
```

工作台展开“阅读顺序”，逐路核对同对相邻、只隔一段和三份同侧在前的次数。随机间隔时，每包至少 12 段就至少隔两段，6 至 10 段至少隔一段。更短的包保留随机间隔的全部可能。4 段强行不相邻会直接暴露配对。其他长度的限制也会让位置更容易猜，详见[阅读顺序检查](../reports/reading-order.md)。包内顺序由发放页和分工摘要绑定。这个选项也适用于连续号码或长消息的 `blind` 命令，和号码内容的 `--balanced` 分开选择。

- 在组织者页面下载并核对分工表，保存为同目录的 `roster.csv`。刷新页面不会自动写回浏览器里的编辑。首列为研究标识。读者代号须以字母或数字开头，后续可含短横线与下划线，最长 48 位。保持同一人员跨角色代号稳定。内部代号避免姓名、联系方式和单位。
- 对每一行实际核实 `qualified`、`unexposed`、`independent`、`consent` 后填写 `yes`。同一任务族内的不同模态、录次和阅读包不能交给同一代号，大小写视为相同。认词和报数词表分开，允许一人具备两项资格。手语认词为国家通用手语，报数为台湾手语。请相应的熟练使用者及聋人社群参与审核。
- **建议在分工完成、尚未发包时先保存分工摘要。** 第一条命令单独执行，会生成一次性的 `assignment.json`。其中包含研究标识、每份发放页面与分工表的 SHA-256，如当时核验了采集包，还会包括对应验收摘要。把命令输出中 `assignment.sha256` 的值另存到独立的保管位置，下面用环境变量 `M2M_ASSIGNMENT` 引用。原表的编码、行尾和顺序也参与核对，冻结后请勿重新导出覆盖。

```bash
.venv/bin/python -m m2m panel private/core-test --freeze --desk
.venv/bin/python -m m2m panel private/core-test --assignment "${M2M_ASSIGNMENT:?}" --inbox private/core-incoming-01 --desk
.venv/bin/python -m m2m panel private/core-test --assignment "${M2M_ASSIGNMENT:?}" --desk --adjudicate
```

原样收取页面导出的 JSON，按到达批次放入新目录。只将尚未导入的回执放入 `--inbox` 指定目录。所有 JSON 都通过结构、随机编号、重复项、完整作答和取值校验后才导入，不移动源件、不覆盖旧件。本批任一回执的资格、同意、独立性、未见题或代号等分工检查有问题时，整批不写入。其他批待分配的阅读包不影响本批。请保留可核对的原始分工和回执，不能通过事后改派代号把不合格的阅读结果算进去。重复执行同一批会报错。需核对状态时去掉 `--inbox`。

**分工核对的边界。** 保存分工摘要是可选步骤。已有回执的研究不能追补发包前记录，沿用原流程时省略 `--freeze` 和 `--assignment`。存在 `assignment.json` 时每次自动核对本地文件，额外传入 `--assignment` 才能检测该文件被删除或与整套材料一同替换。摘要不能证明真实发包时间或身份。有人撤回时优先遵照同意约定处理材料，停止使用原分工统计。若需换人，另立研究，记录原因，重新检查未见题资格，避免将两轮回执混算。

分工有冲突或回收不齐时只提供状态。全部就绪后打开更新后的 `panel.html`。每段 3 人，至少两人给出同一个可读值才算多数。弃答计入准确率分母。Fleiss κ 只统计三人均作答的片段，同时列出分母。没有可用样本或期望一致率为 1 时不报 κ。按模态列出多数读者与各系统同题及整对的四种交集。模型只取独立回答，严禁把前缀取证计入正确数。旧输入与等帧输入的处理不同，详见[等帧对照](video.md)。

## 2. 生成独立的拍摄和审核页面

使用已有计划时跳过第一行。连续号码先用 `number-audit` 核对提示卡和首零、换位覆盖。不要因为看到测试目标或分数而重抽。将原始计划摘要单独保存。`field-kit` 默认只带开发素材，生成时只能写入新目录。已经生成的页面可直接用最后一行只读检查。

```bash
.venv/bin/python -m m2m number-plan private/numbers
.venv/bin/python -m m2m number-audit private/numbers
.venv/bin/python -m m2m field-kit private/numbers private/numbers-dev --split dev
.venv/bin/python -m m2m field-kit private/numbers private/numbers-dev --split dev --verify
```

发放前用生成时的同一版本执行 `--verify`。它从原计划重新计算本分集的全部页面，逐个比较内容和文件名，拒绝多余、遗漏、替换或链接的页面。核对 `verified` 为真，`pages_sha256` 与生成时另存的摘要相同。长消息用 `private/messages private/messages-dev`。提示卡上的目标属于私有材料。

若采用[按难例分层的方案](studies.md#另一种选择按难例分层)，在新计划首次生成时指定 `--balanced`。全文的 `private/numbers` 和 `private/numbers-*` 对应改为 `private/numbers-balanced` 和 `private/numbers-balanced-*`。原有计划继续沿用原路径。两套数据分开保管。

1. 组织者打开 `private/numbers-dev/index.html`，分配 `record/` 内单个角色文件。只有复核人员接触 `review.html`。拍摄者确认同意后可主动启用摄像头，倒计时后录制，逐条回放和下载。页面不请求麦克风。页面被隐藏时会停止摄像头，未下载的内容可能丢失。无法从本地文件启用摄像头时，可将页面作提示卡，用单独设备录制。
2. 一镜完成整条目标，提示、声音、字幕和编号均不能成为线索。使用至少 20 帧/秒、短边至少 320 像素的素材，建议 30 帧/秒以上。预览估计只供提醒。将选定的单个原片命名为 16 位编号，保留实际的 `.mp4`、`.mov` 或 `.webm` 后缀。不要保留浏览器自动添加的重名尾缀。每个分集的原片单独放一个目录，按下方示例命名。
3. 在 `review.html` 中载入原片，先独立解读，再揭示参考。检查同意、画面、含义三项。每个角色只对应一人，录次间换人，分集间换人。确认后下载 `review-dev.json`。审核结果逐条绑定原片 SHA-256 和计划，重拍后重新审核。允许分批导出不重叠的记录，后续重复传入 `--decisions`。

## 3. 验收素材，逐帧复核异常

第一条命令只做检查。第二条要求开发集全部通过三项审核，写入一个新目录。先确认原片被批准后才会从文件副本解码，不访问被拒片段的画面。原始目录不做修改。输出为去音轨与额外元数据的 H.264 任务、复核表和 `receipt.json`，不复制原始文件。回执关联原片、规范化视频、显示时间戳、预览、审核表与排期。将命令输出的 `receipt_sha256` 保存在独立位置，以下示例中用环境变量 `M2M_RECEIPT` 表示该值。

```bash
.venv/bin/python -m m2m intake private/numbers --recordings private/numbers-raw-dev --decisions private/review-dev.json
.venv/bin/python -m m2m intake private/numbers --recordings private/numbers-raw-dev --decisions private/review-dev.json --output private/numbers-intake
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-intake --expected "${M2M_RECEIPT:?}" --screen private/numbers-screen.html
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-intake --expected "${M2M_RECEIPT:?}" --recordings private/numbers-raw-dev --decisions private/review-dev.json
```

- 不带原片时重算已封装材料的一致性。带原片与审核时还会重做转码并核对摘要。不同 FFmpeg 或编码器版本可能输出不同字节，复核时保留原环境。未提供外部摘要只能检查内部一致性，不能证明来源或授权。
- 复核页必须放在验收目录之外，默认只显示开发集。可在视频中查看低运动、亮度异常、相同预览、异常帧差和长间隔。时间标记来自帧的实际显示时间。自动提示只供复查，不能证明一镜到底，也不自动剔除材料。参见[公开接缝压力测试](../reports/screen.md)。
- 相邻帧间隔达到 250 毫秒时提示。平均速度低于 20 帧/秒或时间戳不递增时拒绝转码。逐帧比较源片与规范化视频，时间差容许 24 微秒。浏览器预览参考 [requestVideoFrameCallback](https://developer.mozilla.org/en-US/docs/Web/API/HTMLVideoElement/requestVideoFrameCallback)，转码使用 [FFmpeg 的直通帧率与时间基准选项](https://www.ffmpeg.org/ffmpeg.html)。核对时仍要查看动作完整度、自然度、遮挡、字幕与切镜。

## 4. 分发新材料、收件与争议复看

通过现场复核后，才为对应分集创建盲读包。始终使用同一个工作目录、排期和独立保存的回执摘要。`--audit-plan` 还会排查录制与阅读代号重叠。此排查依赖组织者跨角色一致地使用代号，不能识别同一人改用别名。命令中的 `private/numbers-incoming-01` 是一批新回执所在的本机目录。

```bash
.venv/bin/python -m m2m blind private/numbers-read --split dev --number-suite private/numbers-intake/suite/dev
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --init --desk
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --inbox private/numbers-incoming-01 --desk
.venv/bin/python -m m2m panel private/numbers-read --number-suite private/numbers-intake/suite/dev --audit-plan private/numbers --expected "${M2M_RECEIPT:?}" --desk --adjudicate
```

发包与收件按第 1 节操作。上面的命令展示未冻结的用法。如需保存分工摘要，在分工完成后将初始化命令里的 `--init` 换为 `--freeze` 单独执行一次，其后每条核验命令都加上该研究的 `--assignment` 和对应值，始终保留同一组 `--audit-plan` 与 `--expected`。每个研究和分集独立保管摘要。长消息同理。

**开发盲读收齐时**，把输出中的 `panel_sha256` 独立保存，下文用 `M2M_DEV_PANEL` 引用。只有全部回执、分工与资格检查均通过才有此项。它绑定实际页面、每个随机题号的顺序、分工表和原始答卷，也包括当时使用的验收和分工摘要。它与发包前的 `assignment.sha256`、验收时的 `receipt_sha256` 用途不同。它不对事后意见、人员真实身份或作答过程作证明。

新号码每路有两位表达者，分配给不同读者组。分析中分开看首零、重复、相邻重复、位数、替换和换位。检查两组是否都能读对同一号、是否重复认成同一错误值。分母与[试采决策](studies.md#试采的决策)一致。分组有重叠，不横向求和。

**检查同一批人能否读对两侧。** 工作台按每路和录次列出 0 至 3 人整对读对的分布。若两个视频各有两票正确，却只有一人同时读对，两个片段都在待查任务中标记。查看[两种计分口径](studies.md)与对应的模型命中后，仍需结合原片判断歧义来自哪里。此项不改变原有逐题多数结果。

**检查先后差异。** 收齐后核对每路各录次的先列、后列命中数。对同一片段分别在先列、后列都有判断时，工作台才纳入可比片段，分母同时列出。读者能回看、跳题，系统不知道实际的观看顺序。差异只供复查。

**复看不改分。** `--adjudicate` 在分工与回执均齐全后生成本地 `adjudicate.html`，列出非全票正确、存在备注或有画面提示的题。先独立复看片段，再比较同对其他侧和录次，必要时显示参考。页面不含模型答案、读者代号或备注原文。选择可能原因与建议处理方式，按“记录本项”后导出意见。可以分次复核。再次执行同一命令并追加 `--decisions private/已下载的意见.json`，可核验并恢复意见。意见与本次分工、实际回执、问题清单和已使用的验收摘要绑定。保留每次下载的原文件。复核意见不会重写原题、答案、成绩，也不会自动删除片段。

## 5. 什么时候进入测试和长消息

优先看独立盲读、不可辨率、两位表达者的差异和错误是否集中在特定位置。若读者也常混淆，先复核素材和表达规则，另开版本，保留原失败。开发结束后再决定是否启用测试。使用原计划，测试录制者不得出现在开发集。以下为获准启动测试后才使用的命令。

```bash
.venv/bin/python -m m2m field-kit private/numbers private/numbers-test --split test
.venv/bin/python -m m2m intake private/numbers --include-test --dev-expected "${M2M_RECEIPT:?}" \
  --recordings private/numbers-raw-dev --decisions private/review-dev.json \
  --recordings private/numbers-raw-test --decisions private/review-test.json \
  --output private/numbers-full
.venv/bin/python -m m2m verify-intake private/numbers private/numbers-full \
  --expected "${M2M_FULL_RECEIPT:?}" --dev-expected "${M2M_RECEIPT:?}" \
  --screen private/numbers-test-screen.html --split test
```

完整包使用新的外部摘要。`--dev-expected` 另填最初开发包的回执摘要，合并和复查时都会只用开发条目重建旧回执。它核对原片、规范化视频、人员代号、审核字段、排期和画面检查，忽略后来因测试集加入才出现的跨集预览匹配。若不一致，保留原件，检查授权变更、重拍或编码环境等原因。未传此选项时只检查当前包。

盲读换成新目录。保留旧开发回执与开发包供逐条核对。测试不沿用开发人员，也不据测试分数挑选版本。录制前就应核对两阶段人员安排。下面的可选联查适用于已用 `--audit-plan` 复核开发盲读并保留完成摘要的研究。

```bash
.venv/bin/python -m m2m blind private/numbers-test-read --split test --number-suite private/numbers-full/suite/test
.venv/bin/python -m m2m panel private/numbers-test-read \
  --number-suite private/numbers-full/suite/test --audit-plan private/numbers \
  --expected "${M2M_FULL_RECEIPT:?}" --dev-panel private/numbers-read "${M2M_DEV_PANEL:?}" --init --desk
```

此后核对、冻结与收件都保留同一组 `--dev-panel` 参数，只在第一次使用 `--init`。系统从合并包重建开发回执，重查开发页面、分工和答卷。开发读者出现在录制表时，整项联查停止。测试阅读包沿用开发读者时，标出该包的冲突并阻止相应收件。若测试分工在联查下冻结，省去联查参数也无法通过。读者代号不写入页面或结果。未启用联查时，`--audit-plan` 仍检查当前读者和录制者，但不会读取另一个阶段的盲读记录。代号不同的同一人仍需组织者辨认。

长消息的[人员安排与语义规则](collection.md)独立。用 `plan` 创建长消息计划，也可以沿用现有计划。与号码原片、审核、验收及盲读文件分开保存。

```bash
.venv/bin/python -m m2m plan private/messages
.venv/bin/python -m m2m field-kit private/messages private/messages-dev --split dev
.venv/bin/python -m m2m intake private/messages --recordings private/messages-raw-dev --decisions private/messages-review-dev.json --output private/messages-intake
.venv/bin/python -m m2m verify-intake private/messages private/messages-intake --expected "${M2M_MESSAGE_RECEIPT:?}" --screen private/messages-screen.html
.venv/bin/python -m m2m blind private/messages-read --split dev --message-suite private/messages-intake/suite/dev
.venv/bin/python -m m2m panel private/messages-read --message-suite private/messages-intake/suite/dev --audit-plan private/messages --expected "${M2M_MESSAGE_RECEIPT:?}" --init --desk
```

长消息读者需要填写理解到的整句、事项和明确的肯定或否定，补充实际看出的其他事实，或整条弃答。至少两人提交同一组规范化事实才形成多数。逐字段投票可能拼出无人回答过的句子，因此只把目标字段读对单列为诊断。文字转录只比较普通话口型与书写。自然手语允许不同语序，不按逐字一致打分。自定题库时各步都传同一份 `--pairs`。

## 仅演练流程

```bash
.venv/bin/python -m unittest tests.test_field tests.test_panel tests.test_screen tests.test_pilot tests.test_message_reading tests.test_reading_order -v
.venv/bin/python -m tests.rehearse
.venv/bin/python -m tests.rehearse --balanced --space-pairs
```

后两条分别演练默认方案和两项新选项的组合。每次用临时色卡走遍 684 个采集位置，生成并核验 2,052 次模拟判断。会重新解码多次，耗时较长。脚本不接受研究路径，临时输出随测试结束清除。浏览器验收另见[界面指南](webui.md#可选的离线浏览器验收)。机械演练不能验证人是否理解说明、手语是否自然、授权真实性或模型能否完成新任务。
