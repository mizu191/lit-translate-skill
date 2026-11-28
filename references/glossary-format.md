# 术语表格式与维护约定

术语表是全篇翻译一致性的核心，必须作为**真实文件**维护，并在每一段翻译时强制对照。

## 存储格式

建议同时维护两种视图，内容一致：
- `glossary.json`：机器可读，供脚本核验。推荐条目数组；脚本也接受 `{"attention":"注意力","token":"词元"}` 直接映射或 `{"glossary":[...]}`/`{"terms":[...]}` 包装形式。
- `glossary.md`：人类可读，供翻译时查阅。

`glossary.json` 为数组：

```json
[
  {"term": "randomized controlled trial", "translation": "随机对照试验", "source_aliases": ["randomised controlled trial"], "forbidden_translations": ["随机化对照试验"], "first_location": "p01-b003", "note": ""},
  {"term": "attention", "translation": "注意力", "source_aliases": [], "forbidden_translations": ["注意机制"], "first_location": "p02-b004", "note": "论文术语，非日常‘注意’"},
  {"term": "LDL-C", "translation": "LDL-C", "source_aliases": [], "forbidden_translations": [], "first_location": "p01-b004", "keep_original": true, "note": "原文未给全称，保留缩写"}
]
```

字段含义：
- `term`：原文标准术语；`translation`：全篇唯一锁定译名。
- `source_aliases`：原文中允许出现的拼写变体，仅用于匹配原文，不代表可采用多个中文译名。
- `forbidden_translations`：已发现或明确禁止的替代译法；核验脚本发现后立即报警。
- `keep_original`：缩写、化学式、基因名等需保留原文时为 `true`，此时 `translation` 与原文形式一致。
- `first_location`：首次出现段 ID；`note`：词义、语境或译法依据。

`glossary.md` 为表格：

```markdown
| term | translation | first_location | note |
|---|---|---|---|
| randomized controlled trial | 随机对照试验 | p01-b003 | |
| attention | 注意力 | p02-b004 | 论文术语 |
```

## 抽取规则

优先抽取以下候选，避免把普通词误收为术语：
1. 全大写缩写（如 `LDL-C`、`MRI`、`PCR`）。
2. 首字母大写短语（排除句首词）：`Randomized Controlled Trial`。
3. 连续名词短语（形容词+名词、名词+名词）：`primary endpoint`、`placebo group`。
4. 数学/统计/实验标记：`p<0.001`、`95% CI`、`mean ± SD` 不译，但可登记以提醒“不译”。
5. 材料/试剂/仪器专名：`Bruker Avance III 600 MHz spectrometer` 这类可保留品牌/型号。

## 锁定与回填

1. 术语首次出现时确定译名并登记 `first_location`。
2. 之后每次出现必须使用同一译名，不允许同义替换（如既用“随机试验”又用“随机化试验”）。
3. 若后续发现更优译法，只能**统一回填**：更新术语表，并回改已译所有段落，保证全篇单一译名。
4. 同一英文词在不同语境有不同译法时，拆成两条术语表记录并写明 `note`（例如 `model` 的“模型/建模”），不得无规则混用。

## 缩写与全称

- 首次出现用全称译文 + 英文缩写：如 “低密度脂蛋白胆固醇（LDL-C）”。
- 之后可只用缩写；缩写本身不译，全篇统一。
- 若原文只用缩写未给全称，不补造全称；`note` 标 `原文未给出全称`。

## 特殊项

- 化学式、基因名、蛋白名、物种名：保留原文形式或采用规范中文名并登记；不确定时保留原文并标 `untranslatable`。
- 度量单位：保留符号（`mg`、`mL`、`°C`）或在术语表统一约定译法（`mg/天`），全篇一致。
