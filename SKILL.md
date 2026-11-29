---
name: lit-translate
description: 科学文献与直接给定科研文本的中英互译（默认英译中）。从原文抽取并锁定术语表，按语义边界逐段翻译，输出带页码/块号或输入段号的双语对照，保留数字、单位、公式、图表编号、文献引用、否定与限定关系，运行确定性核验并给出需人工确认清单。当任务要求翻译摘要、方法、正文、图注、表头，或要求术语一致、双语对照、译文核验、回译检查时使用。
---

# 科学文献翻译（双语对照与核验）

目标是把真实科研材料完整翻译成可复核的双语结果，而不是摘要、改写或只给大意。默认英译中；任务指定其他方向时按任务执行，仍保留相同证据与核验标准。

## 短文本快速路径（优先判断）

若 `task.md`/`case.json` 直接给出不超过约 2000 字符的待译科研文本，不要走 PDF 抽取流程：只截取明确待译原文到 `source_text.txt`，用 `segment.py` 分段；题面已给术语表时直接使用（支持 `术语:译名` 的 JSON 映射）；完成翻译后运行 `verify_translation.py`、`make_result.py`、`validate_result.py`。只有任务明确要求时才增加回译。不得因流程复杂而省略实际译文或最终文件。

## 不可违反的规则

1. **只以实际输入为据**。先读 `/input/case.json`、`task.md` 和实际材料，不依据文件名或领域标签猜内容；读不出标 `未识别/缺失`。
2. **不漏、不重、不增译**。标题、摘要、正文、图注、表头、公式编号和任务指定范围内的其他内容都纳入；每段译文一一对应原文 ID。
3. **术语表必须执行而非展示**。每次出现已登记术语都使用锁定译名；新术语先登记，再译并回填此前译文。
4. **可核验要素不得改动**。数字、单位、公式、图表编号、文献引用标记原样保留；否定、限定、因果、让步和指代等义保留。
5. **不确定不写成事实**。无法识别、材料冲突、译法歧义均写入 `uncertainty`，并给人工接管位置。
6. **不编造增益或评分**。只报告本次真实产物与核验计数，不虚构与基础 Agent 的比较结果。

## 路径与最终产物

- 工作文件放 `/app/work/`；最终结果放 `/app/output/`。
- 必须生成 `/app/output/result.json` 和 `/app/output/bilingual.md`。
- 同时保留 `aligned.json`、`glossary.json`、`verification.json`；有不确定项时保留 `uncertainty.json`。
- `result.json` 至少含：`case_id`、`status`、`status_reason`、`result`、`evidence`、`uncertainty`、`glossary`、`verification`、`change_log`，并覆盖 `output_contract` 要求的每个字段。
- 先尽早写出诚实的 `partial` 结果，再逐步补全；不要在预算耗尽时只留下聊天文字。

## 工作流

### 1. 识别任务、材料与输出契约

先 `ls -la /input`，读取实际 `case.json` 和 `task.md`。确认：
- `case_id`、翻译方向、目标区间、是否要求回译/术语表/问题回答；
- `output_contract`（或 `outputContract`）的字段名与必填项；
- 待译内容是直接写在 `task.md`/`case.json` 中，还是另有 PDF/文本材料。

若任务文本直接给出待译内容，**不要虚构 PDF 需求**，直接把该文本作为原文。若 `output_contract` 缺失，使用上述默认字段并在 `uncertainty` 记录。

### 2. 抽取原文并保留定位

- 直接文本：仅截取题面明确要求翻译的原文区间，写入 `/app/work/source_text.txt` 后运行 `scripts/segment.py source_text.txt segments.json`；不要把任务说明、评分规则当作待译正文。证据写 `{"source":"task.md","paragraph":1}`。
- 有文字层 PDF：优先用平台 PDF 文本工具抽取页码、块号和坐标；无合适工具时运行 `scripts/extract_pdf.py input.pdf blocks.json`。
- 双栏/多栏 PDF：依据块坐标按栏恢复阅读顺序，不横向拼接同一行的左右栏；跨栏标题、图注单独成段。
- 扫描件：OCR 后逐页记录来源；低置信度或模糊文字标 `未识别`。若 OCR 不可用，产出 `partial/unable` 并明确位置。
- 图片公式/表格：保留图片或区域引用并标 `未识别公式/表格`，绝不臆造符号或数值。

### 3. 分段并建立一一对应

使用 `scripts/segment.py` 切分，再检查边界：
- 标题、摘要、章节标题、正文段、图注、表头、公式说明、脚注和参考文献条目分别处理。
- 合并仅由 PDF 换行、跨页、跨栏造成的同一段；不得以句号为唯一依据拆散表格或公式。多行公式、LaTeX 或表格内容保持原换行，不与相邻正文误接。
- PDF 段 ID 用 `p{页码}-b{块号}`；直接文本用 `input-b001` 等。跨页段保留首块 ID，并在 `evidence.pages` 列出全部页码。
- 保存 `segments.json`；记录原始块数、切分后段数和手工修正到 `change_log`。

### 4. 建立并锁定术语表

先运行 `scripts/extract_terms.py segments.json candidates.json`，再由模型筛选候选、确定唯一译名。每条至少包含：

```json
{"term":"primary endpoint","translation":"主要终点","source_aliases":[],"forbidden_translations":["首要终点"],"first_location":"p01-b004","note":""}
```

- 缩写首次出现用“全称译文（缩写）”；原文未给全称时不补造，之后保留缩写。
- 同一英文词确需不同译法时，按不同词义分别登记并写清语境，不得随意替换。
- 已在题面给定术语表时逐条服从，不另起译名。
- 术语译法改变时，更新全篇所有已译段并在 `change_log` 记录回填。

### 5. 逐段翻译，保留上下文与证据

按原文顺序翻译；长文分批时携带前一末段、后一首段及已锁定术语表，但只输出当前批次，避免重复。每段写入 `aligned.json`：

```json
{"id":"p03-b012","source":"抽取的原文","target":"中文译文","kind":"body","evidence":{"page":3,"block":"b012"}}
```

逐句遵守：
- **数字与单位**：保留小数、负号、百分号、指数、置信区间和统计量；不四舍五入、不换算。单位保留符号或采用全篇一致的中文等价写法。
- **公式**：LaTeX、变量、上下标和公式编号原样保留，不重排、不改名。
- **图表与引用**：`Figure 2`、`Table 1` 统一为 `图 2`、`表 1`；`[12]`、`[3,5]`、`(Smith et al., 2020)` 等标记不丢失。
- **否定与限定**：`not/no/without/unless/neither…nor`、`only/at most/at least/exclusively` 和 `all/each/any/some` 等义译出，不能遗漏或反转。
- **逻辑与指代**：保留因果、条件、比较和让步方向；代词指代不明时标 `[指代推断]` 并写入 `uncertainty`。
- **被动与情态**：保留被动语义和 `may/could/suggest` 等证据强度，不把可能写成必然。
- **参考文献条目**：作者、年份、期刊、DOI 保持原样；未要求时不强行翻译专名。

若任务还要求问答或差异清单，单独给 `answer`/`differences`，每条附对应段 ID，不能用译文替代问题答案。

**回译任务（仅当任务明确要求）**：先完成并核验中文译文，再逐段独立回译为原文语言，不得直接复制原文冒充回译。保持相同段 ID，运行 `scripts/backtranslation_check.py` 比对数字、引用、公式、否定/限定和术语变体。模型再逐段判断语义差异，写入 `extras.json`：

```json
{"back_translation":[{"id":"input-b001","back_translation":"..."}],"differences":[{"id":"input-b001","type":"terminology|number|unit|negation|scope|logic|omission|addition","original":"相关原文","back_translation":"相关回译","impact":"语义影响","correction":"建议修正"}],"corrections":["汇总修正建议"]}
```

没有差异时写空数组并说明已检查；脚本的表层一致不等于语义完全一致。

### 6. 运行核验并修复到可交付

运行：

```bash
python /skills/weekly-skill/scripts/verify_translation.py aligned.json glossary.json verification.json
```

逐项处理报告，而不是把警告原样当最终结果：
1. 原文段数 = 译文段数；ID 唯一，无漏段、重段、错位。
2. 数字与单位一一对应；公式、图表编号和引用标记保持一致。
3. 每个已登记术语的每次出现都命中锁定译名；禁用译法清零。
4. 否定、限定、因果、让步、指代、被动与情态等义。
5. 每段都有页码/块号或输入文件段号。
6. 自动警告已修复；确实无法判断的转入 `uncertainty`，并在 `bilingual.md` 列出。

修复后**重新运行核验**。通常最多两轮集中修正；未改动的段落不要反复重译。报告中的计数写入 `result.metrics.verification_summary`，但不得把脚本通过宣称为语义完全正确。

### 7. 按原始契约写出结果

优先用原始 `case.json` 组装，使 `case_id` 和 `output_contract` 同时生效：

```bash
python /skills/weekly-skill/scripts/make_result.py /input/case.json aligned.json glossary.json success uncertainty.json verification.json extras.json
python /skills/weekly-skill/scripts/validate_result.py /input/case.json /app/output/result.json
```

- `status` 只能取 `success`、`partial`、`unable`、`refused`。
- 未识别的契约字段保持 `null` 并明确列出，不把契约说明文字复制成答案。
- 若契约规定嵌套数组的段内字段名或字符串元素，使用组装器适配；缺失的必需子字段显式标为 `null` 并降级，不能编造。
- 最后重新读取 `/app/output/result.json`，确认 JSON 可解析、`case_id` 正确、契约字段齐全、双语文件存在。

## 异常处理与降级

- 材料缺失：`refused`，说明缺什么、停在哪一步、人工应补哪个文件。
- 部分页无法识别：`partial`，其余页照常翻译，逐页列出缺口。
- 任务方向或范围不明：采用最保守且可复核的解释，并记录假设。
- 工具失败：换用声明过的备用路径；不得把“工具不存在”写成“原文不存在”。
- 预算不足：先保存已完成部分及核验报告，标 `partial`，不要声称全文完成。

## 最小调用示例（仅为接口示意）

直接输入一句话时，输出片段为：

```json
{"case_id":"demo","status":"success","result":[{"id":"input-b001","source":"Samples were lyophilized for 48 h.","target":"样品经冻干处理 48 h。","evidence":{"source":"task.md","paragraph":1}}],"glossary":[{"term":"lyophilized","translation":"冻干","first_location":"input-b001"}],"uncertainty":[]}
```

## 随附资源

本 Skill 通常安装在 `/skills/weekly-skill/`；若实际路径不同，使用加载时报告的 Skill 目录。
- `references/output-contract.md`：结果字段与定位规范。
- `references/glossary-format.md`：术语表维护与回填规则。
- `references/verification-rules.md`：语义核验清单。
- `scripts/`：`extract_pdf.py`、`segment.py`、`extract_terms.py`、`verify_translation.py`、`backtranslation_check.py`、`make_result.py`、`validate_result.py`，均只用 Python 3 标准库（PDF 备用脚本调用系统 `pdftotext`）。
