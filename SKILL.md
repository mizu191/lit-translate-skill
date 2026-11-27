---
name: lit-translate
description: 科学文献中英互译（默认英译中）。从原文抽取领域术语并建立、锁定术语表，按语义边界逐段翻译，输出段落级双语对照，保留数字、单位、公式、图表编号、文献引用、否定与限定关系，并自动核验、给出需人工确认清单。当任务要求翻译论文摘要/方法段/正文/图注/表头，或要求术语一致、双语对照、译文核验、回译检查时使用。
---

# 科学文献翻译（双语对照与核验）

把真实科研文献翻译成可核验的双语对照结果。默认方向为英译中，中文译名以术语表全篇锁定。若任务指定其他方向，按任务执行并保持同样的核验标准。

## 铁律（先于一切）

1. **原文是事实依据**。不依据领域标签、记忆或猜测补造内容；读不出就标 `未识别/缺失`，绝不编造数字、公式或文献。
2. **术语表必须真正执行**。每译一段都对照已锁定术语表；术语表不是写在提示里的“建议”，而是逐段检查的强制约束。
3. **数字、单位、公式、图表编号、文献编号、否定与限定必须原样或等义保留**。宁可译文生硬，也不可改动这些可核验要素。
4. **每一段译文都能指回原文**。输出必须带原文定位（页码/块号/段落号）。
5. **译不准就明确标注**。不确定、无法判断、多义、材料冲突，写入“不确定项”，不写成事实。

## 输入

运行时输入在 `/input/`：`case.json` 与 `task.md`（可能合并或改名，先 `ls /input` 确认）。
- `case.json`：包含 `case_id`、任务说明、材料路径、`output_contract`（输出字段要求）。
- `task.md`：人类可读的任务要求。
- 科研材料：通常是 PDF（位于 `/input/` 或 `case.json` 材料路径字段指向的位置）。

## 输出

写到 `/app/output/result.json`，并在 `/app/output/` 放人类可读的双语对照 `.md`。`result.json` 必须包含：
- `case_id`：从输入原样复制。
- `output_contract` 要求的全部字段（保留原字段名）。
- `status`：`success` / `partial` / `unable` / `refused` 之一，附 `status_reason`。
- `result`：结构化翻译结果（见 `references/output-contract.md`）。
- `evidence`：每条结论的原文定位（页码/块号/段落号）。
- `uncertainty`：未报告、无法判断、缺失、冲突项列表。
- `glossary`：术语表（术语、锁定译名、首次出现位置）。
- `change_log`：处理过程中对原文/译文的修改记录。

## 工作流

### 第 1 步：读取输入并定位材料
读 `/input/case.json`、`task.md`，确认 `case_id`、任务边界、翻译方向、目标区间（全文/某段/摘要/方法/图注）。定位材料文件；若 `output_contract` 或材料路径缺失，如实记入 `status_reason` 和 `uncertainty`。

### 第 2 步：抽取原文文本（保留定位）
- PDF 有文字层：用 pdf-text-tool 抽取，保留页码与块号（block id），尽量保留标题层级、图注、表头、公式、参考文献的结构标记。
- 无文字层/扫描件：用 OCR，逐页记录 `ocr` 来源与置信度；模糊处标 `未识别`。
- 公式/表格若为图片：保留图片引用（如 `[FIG: page3_top]`）并标 `未识别公式/表格`，不臆造其内容。
- 材料残缺或语言混杂：只记录实际可见内容，不补写缺失部分。

### 第 3 步：分段（语义边界 + 稳定 ID）
把抽取文本切成翻译单元：
- 以语义边界分段：标题、摘要、章节标题、正文段、图注、表头、脚注、参考文献各自为单元。
- 正文段以自然段为界；跨页/跨栏/跨章节的段要**接续成一段**，不重复、不漏译、不错位。
- 每段分配稳定 ID：`p{页码}-b{块号}`（如 `p03-b012`）；同一段跨页时用首块 ID 并在 `evidence` 记全位置。
- 可先用 `scripts/segment.py` 做确定性切分，再修正边界。

### 第 4 步：建立并锁定术语表
- 用 `scripts/extract_terms.py` 从原文抽取候选术语（大写短语、缩略词、高频名词短语、领域标记）。
- 为每个术语确定**唯一**中文译名，写入 `glossary`（JSON：`term`、`translation`、`first_location`、`note`）。
- 术语表一经锁定，全篇（标题、摘要、正文、图注、结论）必须使用同一译名；出现新术语先登记再译，并回填已译部分。
- 术语表格式见 `references/glossary-format.md`。

### 第 5 步：逐段翻译（双语对照）
按分段顺序逐段翻译。每一段输出四元组：

```json
{"id":"p03-b012","source":"原文（原样，含公式/引用标记）","target":"中文译文","evidence":{"page":3,"block":"b012"}}
```

翻译时逐句遵守：
- **术语**：只用术语表锁定译名；未登记术语先登记再译。
- **数字与单位**：数字原样（含小数、百分号、指数、负号、统计量）；单位保留原文符号或采用国标中文，全篇一致（如 `5 mg/day` → `5 mg/天`）。不得四舍五入、不得换算。
- **公式**：LaTeX/符号原样保留，不重排、不改变量名；公式编号（如 `(3)`、`Eq. (3)`）保留。
- **图表编号**：`Figure 2`、`Table 1`、`Fig. S3` 等统一译为 `图 2`、`表 1`，全篇一致。
- **文献引用**：`[12]`、`[3,5]`、`(Smith et al., 2020)` 等标记原样保留。
- **否定与限定**：`not/no/without/unless/neither…nor`、`only/at most/at least/unless/exclusively`、`all/each/any/some` 必须等义译出，不得遗漏或反转。
- **因果/让步/指代**：`because/thus/therefore`、`although/despite/however`、代词指代对象要译准；指代不明确时标 `不确定` 并补出最可能指代（标注 `[指代推断]`）。
- **被动语态**：英译中时保留被动语义（如 `were lyophilized` → `经冻干处理`），不擅自改主动并改变施事/受事。

### 第 6 步：核验（自检，逐条执行）
用 `scripts/verify_translation.py` 做确定性检查，并逐条人工核对：
1. 数字/单位与原文一一对应（无增删、无改动）。
2. 公式、编号、图表编号、文献标记原样保留。
3. 否定、限定、因果、让步、指代等义。
4. 术语全篇一致（对照术语表回填）。
5. 段落完整（不漏、不重、不错位；段号与原文一一对应）。
6. 每段可指回原文定位。
任何不确定项写入 `uncertainty`，并给“需要人工确认清单”。

### 第 7 步：写输出
- 用 `scripts/make_result.py`（或按 output-contract）组装 `/app/output/result.json`。
- 同时写 `/app/output/bilingual.md`（人类可读双语对照，含段落 ID 与证据列）。
- 若 `output_contract` 有额外字段，全部覆盖；无法覆盖的字段写 `null` 并在 `status_reason` 说明。

## 异常处理（分级降级）
- 文字层缺失 → OCR；模糊处标 `未识别`，不猜。
- 公式/表格为图片 → 保留图片引用，标 `未识别公式`，不臆造。
- 参考文献无法解析 → 原样复制可见内容，标 `未解析`。
- 原文残缺/语言混杂 → 只译可见部分，缺失处标 `原文缺失`。
- 材料缺失 → `status=refused`，`status_reason` 写清缺什么、在哪一步中断、可人工接管位置。
- 任务方向/区间不明确 → 先按最合理解释执行，并在 `uncertainty` 记录假设。

## 最小调用示例（示意，非正式结果）

输入 `/input/case.json`：
```json
{"case_id":"demo","material":"/input/demo.pdf","output_contract":{"result":"translation","evidence":"evidence","status":"status"}}
```

调用：加载本 Skill，按第 1–7 步执行。

示意输出 `/app/output/result.json`（片段）：
```json
{"case_id":"demo","status":"success","result":[{"id":"p01-b003","source":"We report a 12-week randomized trial of 240 participants.","target":"我们报告了一项为期 12 周、共 240 名受试者的随机试验。","evidence":{"page":1,"block":"b003"}}],"glossary":[{"term":"randomized trial","translation":"随机试验","first_location":"p01-b003"}],"uncertainty":[]}
```

## 参考文件

本 Skill 在评估环境安装于 `/skills/weekly-skill/`（若实际路径不同，以加载时报告的 Skill 目录为准，脚本用该目录下的相对路径）。
- `references/output-contract.md`：result.json 字段规范。
- `references/glossary-format.md`：术语表格式。
- `references/verification-rules.md`：核验规则详表。
- `scripts/`：`segment.py`、`extract_terms.py`、`verify_translation.py`、`make_result.py`（Python 3 标准库，无第三方依赖）。
