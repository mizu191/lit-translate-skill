# lit-translate：科学文献翻译 Skill

可被 Agent 调用的科学文献中英互译 Skill，聚焦四个高频难点：**术语一致、段落完整、关系准确、可核验**。

## 用途与适用条件

- 把真实论文（摘要、方法段、正文、图注、表头、结论）翻译成**段落级双语对照**结果，而不是只给大意或改写。
- 默认英译中；任务指定其他方向时按任务执行。
- 适合：术语表驱动翻译、长文分段续译、双语对照排版、译文核验与回译检查。
- 不适合：纯文学/新闻翻译、不需要回原文定位的快速粗译。

## 依赖与环境

- 运行环境：Linux 容器（评估环境），已内置 `scientific-python`（Python 3）、`pdf-text-tool`、`pdf-render-tool`、`ocr-tool`。
- 本 Skill 的 `scripts/` 全部只用 Python 标准库，无需 `pip install`。
- 需要工具：`pdf-text-tool`（有文字层的 PDF 抽取）、`ocr-tool`（扫描件）、`python`（运行 `scripts/`）。
- 版本：Python 3.8+。

## 文件结构

```
lit-translate/
├── SKILL.md                     # 主指令：工作流、铁律、异常处理
├── README.md                    # 本文档：使用与方法说明
├── references/
│   ├── output-contract.md       # result.json 字段规范
│   ├── glossary-format.md       # 术语表格式与维护约定
│   └── verification-rules.md    # 核验规则详表
└── scripts/
    ├── segment.py               # 语义分段 + 稳定 ID + 跨页接续
    ├── extract_terms.py         # 领域术语候选抽取（缩写/大写短语/名词短语）
    ├── verify_translation.py    # 数字/单位/引用/公式/否定/术语一致性核验
    └── make_result.py           # 组装 result.json + bilingual.md
```

## 调用方式（Agent 视角）

运行时输入在 `/input/`：`case.json`（含 `case_id`、材料路径、`output_contract`）与 `task.md`。加载本 Skill 后，按 `SKILL.md` 的第 1–7 步执行：

```bash
# 1. 抽取 PDF 文本（有文字层）
#    pdf-text-tool 输出 blocks：[{page, block, text, kind}]
# 2. 分段
python /skills/weekly-skill/scripts/segment.py blocks.json segments.json
# 3. 抽取候选术语（模型再筛选、定译名、锁定）
python /skills/weekly-skill/scripts/extract_terms.py segments.json candidates.json
# 4. 逐段翻译，产出 aligned.json（id/source/target/evidence）
# 5. 核验
python /skills/weekly-skill/scripts/verify_translation.py aligned.json glossary.json verify.json
# 6. 组装输出
python /skills/weekly-skill/scripts/make_result.py CASE_ID aligned.json glossary.json success uncertainty.json
```

若评估环境将 Skill 安装到其他路径（如 `/app/submission`），把脚本路径改为该安装根下的 `scripts/`。

## 输入输出解释

- 输入：`/input/case.json`（任务与材料）+ `/input/task.md`（任务说明）+ 材料 PDF。
- 输出：`/app/output/result.json`（机器可读，含 `case_id/status/result/evidence/uncertainty/glossary/change_log`）+ `/app/output/bilingual.md`（人类可读双语对照表）。
- `result` 每项：`{"id":"p03-b012","source":"原文","target":"译文","evidence":{"page":3,"block":"b012"}}`。

## 关键方法

1. **术语锁定与回填**：术语首次出现定译名并登记，之后全篇强制同一译名；改译法必须统一回填已译段落。
2. **语义分段**：标题/摘要/正文/图注/表头/参考文献各自成段，跨页/跨栏段接续，段号与原文一一对应。
3. **关系保留**：数字、单位、公式、编号、引用标记原样保留；否定、限定、因果、让步、指代等义译出。
4. **确定性核验**：脚本比对数字集合、引用标记、公式串、否定/限定词、术语译名唯一性，产出“需人工确认清单”。

## 失败处理

- 文字层缺失 → OCR，模糊处标 `未识别`。
- 公式/表格为图片 → 保留图片引用 + `未识别公式`，不臆造。
- 参考文献无法解析 → 原样复制 + `未解析`。
- 材料缺失 → `status=refused` + `status_reason`（缺什么、中断位置、可人工接管点）。
- 任务方向/区间不明 → 先按最合理解释执行并在 `uncertainty` 记录假设。

## 自查方法

逐段对照 `references/verification-rules.md` 的 9 条核验规则，并运行 `scripts/verify_translation.py`；任何不确定项写入 `uncertainty`，不写成事实。最终 `result.json` 的 `evidence` 必须能回到原文页码/块号。

## 限制与维护

- 术语表需由模型/人工过滤候选并定译名，脚本只做召回，不保证精确。
- 双语对齐以段落为粒度；如需句子级对齐，可在分段后再按句号细分。
- 术语表、分段规则、核验规则均可按新学科文献增补；保持 JSON 结构不变即可复用。
