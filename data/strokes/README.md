# 合成书写的笔顺来源

`medians.json` 取自 [hanzi-writer-data 2.0.1](https://registry.npmjs.org/hanzi-writer-data/-/hanzi-writer-data-2.0.1.tgz)，上游包含 [Make Me a Hanzi](https://github.com/skishore/makemeahanzi) 从文鼎字体提取的数据。2026 年 12 月 16 日，本项目选取试采题目中的 104 个汉字和三路认词的 16 个汉字，仅保留各字的 `medians` 坐标，合并到一个 UTF-8 JSON 文件。未改动笔顺坐标。上游 tgz 的 SHA-256 为 `72baf3d82b114e60d6e40ea05f24d2262a05cd39d544e2f322ba2fceb7beff15`。该数据及此修改按随附的 [Arphic Public License](ARPHICPL.TXT) 提供。

[生成器](../../m2m/synthetic.py)在相邻采样点间插值，抬笔时使用平滑的过渡轨迹。画面没有累计笔迹。除这组汉字之外的新句子可以直接用于真人试采，合成这些句子需要另外提供相应字的笔顺数据。
