# lit-translate：科学文献翻译 Skill

可被 Agent 调用的科学文献与直接给定科研文本的中英互译 Skill，聚焦 **术语一致、段落完整、关系准确、结果可核验**。输出不是摘要或改写，而是带原文定位的段落级双语对照及真实核验报告。

## 适用范围

- 论文标题、摘要、方法段、正文、图注、表头、公式说明与结论翻译。
- 题面直接给出的英文科研句子或段落。
- 术语表驱动翻译、长文分段续译、双语对照、译文核验；任务要求时增加回译差异分析。
- 默认英译中；其他方向按任务说明执行。

## 依赖

- Python 3.8+；全部脚本只使用标准库。
- PDF 文本层：优先使用平台 PDF 工具；备用 `extract_pdf.py` 调用系统 `pdftotext`。
- 扫描件：需要平台 OCR 工具；不可用时应标 `partial/unable`，不得编造识别结果。
- 无需 `pip install`，无需网络、私有文件或手工预处理。

## 文件结构

```text
lit-translate/
├── SKILL.md
├── README.md
├── GITHUB_URL.txt
├── references/
│   ├── output-contract.md
│   ├── glossary-format.md
│   └── verification-rules.md
└── scripts/
    ├── extract_pdf.py          # PDF 文本层备用抽取，页/块定位与低文本警告
    ├── segment.py              # JSON 块或直接 txt/md 输入，语义分段与跨页接续
    ├── extract_terms.py        # 缩写、大写短语与名词短语候选召回
    ├── verify_translation.py   # 数字、单位、引用、公式、图表、否定、术语覆盖核验
    ├── backtranslation_check.py# 回译的数字/引用/公式/否定/术语差异信号
    ├── make_result.py          # 按原 case.json/output_contract 组装最终产物
    └── validate_result.py      # 独立校验 case_id、契约字段、证据与产物存在性
```

## 标准调用流程

短文本直接输入时优先走快速路径：截取明确待译原文 → 分段 → 使用题面或新建术语表 → 翻译 → 核验 → 组装 → 最终校验；不执行无关 PDF 或回译步骤。完整流程如下：

```bash
cd /app/work

# 1. 读取 /input/case.json 与 task.md；若题面直接给文本，跳过 PDF 抽取。
# 2a. PDF 备用抽取（也可使用平台 PDF 工具生成同结构 blocks）
python /skills/weekly-skill/scripts/extract_pdf.py /input/paper.pdf blocks.json
python /skills/weekly-skill/scripts/segment.py blocks.json segments.json

# 2b. 直接文本输入：先把题面中明确的待译原文（不含任务说明）另存为 source_text.txt
python /skills/weekly-skill/scripts/segment.py source_text.txt segments.json

# 3. 术语候选召回；模型筛选并锁定 glossary.json
python /skills/weekly-skill/scripts/extract_terms.py segments.json candidates.json

# 4. 模型逐段翻译，写 aligned.json（id/source/target/kind/evidence）
# 5. 核验；修复警告后重跑，无法解决者写入 uncertainty.json
python /skills/weekly-skill/scripts/verify_translation.py aligned.json glossary.json verification.json

# 6. 若任务要求回译，生成 back_translation.json 并运行差异检查
python /skills/weekly-skill/scripts/backtranslation_check.py aligned.json back_translation.json glossary.json back_check.json
#    模型逐条审阅语义差异，将 back_translation/differences/corrections 写入 extras.json

# 7. 使用原始 case.json，确保 case_id 与 output_contract 字段均被处理
python /skills/weekly-skill/scripts/make_result.py /input/case.json aligned.json glossary.json success uncertainty.json verification.json extras.json
python /skills/weekly-skill/scripts/validate_result.py /input/case.json /app/output/result.json
```

若 Skill 安装根不是 `/skills/weekly-skill/`，替换为实际安装根。`OUT_DIR` 可覆盖默认输出目录 `/app/output`，便于本地测试。

## 输入与输出

### 输入

- `/input/case.json`：读取真实 `case_id`、材料、任务和 `output_contract`。
- `/input/task.md`：读取任务要求；若含待译文本，直接作为原文。
- PDF/文本材料：按实际路径读取，不根据文件名猜内容。

### 输出

`/app/output/` 中至少包含：

- `result.json`：`case_id/status/status_reason/result/evidence/uncertainty/glossary/verification/change_log/metrics/artifacts`，并覆盖 `output_contract` 字段。
- `bilingual.md`：双语段落表、术语表、不确定项与自动核验提示。
- `aligned.json`、`glossary.json`、`verification.json`；有不确定项时包含 `uncertainty.json`。

每个翻译单元：

```json
{"id":"p03-b012","source":"原文","target":"译文","kind":"body","evidence":{"page":3,"block":"b012"}}
```

直接文本使用 `input-b001` 和 `{"source":"task.md","paragraph":1}`，不虚构页码。

## 核心方法

1. **术语锁定与全篇回填**：记录 `term`、`translation`、`source_aliases`、`forbidden_translations`、`first_location`。术语每次出现都必须命中锁定译名；改译法时统一回改。
2. **语义分段与阅读顺序**：保留页/块或输入段号；合并 PDF 换行、跨页/跨栏续段；双栏按栏读取，不横向拼接。
3. **可核验关系保留**：数字采用多重集比对以发现重复数字漏译；单位接受登记过的中英等价写法；公式、引用、图表编号独立检查。
4. **闭环核验**：自动警告必须修复或转为显式不确定项；修复后重跑。脚本通过只说明这些规则通过，不代表语义已被完全证明。
5. **契约安全组装**：识别常见 JSON Schema/字段列表/简单映射形式的 `output_contract`，用真实产物或 `extras.json` 中的任务特定结果填字段；未知字段为 `null` 并列入 `uncertainty`，不复制契约描述冒充答案。
6. **结构化回译审查**：保持段 ID，分别保存 `back_translation`、`differences`、`corrections`；脚本只给表层差异信号，语义差异由模型逐条判断。
7. **独立结果校验**：`validate_result.py` 在提交前重新检查 case_id、必填字段、空结果、重复 ID、证据和产物存在性。
8. **增量交付**：先保存诚实的 `partial` 结果，再逐批补全；长文携带上下文但只输出当前批次。

## 失败处理

- 文字层缺失：OCR；低置信度内容标 `未识别`。
- 公式/表格为图片：保留图片区域引用，标 `未识别公式/表格`。
- 参考文献无法解析：复制可见内容，标 `未解析`。
- 材料缺失：`refused` 并说明需补的文件；部分页缺失则 `partial` 并列出页码。
- 工具不可用：尝试备用路径；不得把工具失败写成原文缺失。

## 自查与复核

1. 比较 `segments.json` 与 `aligned.json` 的数量及 ID 集合。
2. 阅读 `verification.json` 的 `summary`、`human_confirmation`、`term_consistency`。
3. 确认 `glossary_coverage=1`（无术语出现时为 `null`），无禁用译名。
4. 逐段检查否定、限定、指代、被动和情态，这些不能完全由脚本证明。
5. 重新读取 `result.json`，确认 JSON 有效、`case_id` 正确、契约字段无遗漏、产物路径存在。

## 限制与维护

- 术语表支持条目数组、`{"glossary":[...]}`、`{"terms":[...]}` 以及 `{"attention":"注意力","token":"词元"}` 这类直接映射。
- 术语候选脚本以召回为目标，最终术语边界与译名仍需模型判断。
- 双语对齐默认段落级；任务要求句子级时可先按段落再细分，但必须保留稳定 ID。
- 单位等价表、否定/限定词表与术语禁用译法可按学科扩充，JSON 结构保持向后兼容。
- 不随 Skill 提供固定案例答案、白板或预制的基准比较数据。

## 版本记录

- v7：按 `output_contract` 的嵌套数组 Schema 适配段内字段名与字符串数组；最终校验器同步检查必需子字段，缺失时诚实降级。
- v6：术语与同义变体改为词边界匹配，避免 `no` 等短术语误命中长单词，减少假阳性与无效回改。
- v5：分段时保护多行公式/LaTeX 与表格内容，防止数学表达式被按自然段接续规则误合并。
- v4：增加短文本快速路径；术语表兼容直接映射与包装对象；限制重复核验轮次，减少无关工具调用与重复翻译。
- v3：增加结构化回译差异流程与检查脚本；支持 `extras.json` 写入问答/回译/修正结果；新增独立 `validate_result.py` 最终门禁。
- v2：增加直接文本与 PDF 备用抽取；修复术语一致性漏报；增强数字/单位/图表/证据核验；按输出契约安全填值；保存全部审计产物与量化摘要。
- v1：基本分段、术语表、双语对照和结果组装流程。
