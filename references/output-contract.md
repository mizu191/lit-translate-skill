# result.json 字段规范

`/app/output/result.json` 是每个案例的最终结构化结果。字段分三类：输入原样回填、输出契约字段、Skill 附加字段。

## 必填字段（Skill 附加）

| 字段 | 类型 | 含义 | 必填 |
|---|---|---|---|
| `case_id` | string | 从 `/input/case.json` 原样复制 | 是 |
| `status` | string | `success` / `partial` / `unable` / `refused` | 是 |
| `status_reason` | string | 非 success 时的原因与中断位置 | 非 success 必填 |
| `result` | array/object | 主结果：翻译结果，见下 | 是 |
| `evidence` | object/array | 关键结论的原文定位 | 是 |
| `uncertainty` | array | 未报告/无法判断/缺失/冲突项 | 是 |
| `glossary` | array | 术语表条目 | 是 |
| `change_log` | array | 对原文/译文的修改记录 | 建议 |
| `verification` | object | 自动核验报告及需人工确认项 | 是 |
| `metrics` | object | 段数、术语覆盖率、警告数等真实计数 | 是 |
| `artifacts` | object | `aligned.json`、`glossary.json`、`verification.json`、`bilingual.md` 等产物名 | 是 |

## output_contract 字段

`case.json` 里的 `output_contract` 字段必须全部覆盖。读取后按原字段名回填到 `result.json` 顶层；无法判断的字段写 `null` 并在 `status_reason` 或 `uncertainty` 说明。**不得把契约里的字段描述、类型或示例值复制成实际答案**。常见契约字段（如无则省略）：

- `translation`/`paragraphs`/`segments`：映射到双语段落数组。
- `evidence`/`sources`：映射到原文定位数组。
- `glossary`/`terms`：映射到锁定术语表。
- `verification`：映射到本次真实运行的核验报告。
- 其他任务特定字段（如 `answer`、`differences`）：按任务实际结果填写，无法判断时为 `null` 并列入 `uncertainty`。

## result 结构（翻译结果）

`result` 为段落级双语对照数组，每项四元组：

```json
{
  "id": "p03-b012",
  "source": "原文句子或段落（原样）",
  "target": "中文译文",
  "evidence": {"page": 3, "block": "b012", "span": "可选，起止词"}
}
```

`id` 规则：PDF 用 `p{页码}-b{块号}`；直接文本用 `input-b001`。跨页段用首块 ID，并在 `evidence.pages` 记全位置，例如 `{"page":3,"pages":[3,4],"block":"b012"}`。直接文本证据使用 `{"source":"task.md","paragraph":1}`，不得虚构 PDF 页码。

## extras.json（任务特定实际结果）

当契约或任务要求问答、回译、差异或修正建议时，将真实结果放入 `extras.json`，由 `make_result.py` 合并：

```json
{
  "answer": [{"question":"...","answer":"...","evidence_ids":["input-b001"]}],
  "back_translation": [{"id":"input-b001","back_translation":"..."}],
  "differences": [{"id":"input-b001","type":"terminology","original":"...","back_translation":"...","impact":"...","correction":"..."}],
  "corrections": ["..."]
}
```

契约字段优先读取 `extras.json` 中的真实值，再使用通用翻译产物映射；二者都没有时写 `null` 并标 `missing_contract_field`。

若数组字段的 `items` 是字符串，逐段结果转换为目标译文字符串数组。若 `items` 是带 `properties` 的对象，按契约重组段内字段，并识别 `id/segment_id/paragraph_id`、`source/source_text/original/english`、`target/target_text/translation/chinese`、`evidence/locator/source_location` 等等价名称。未知的必需子字段写 `null`，记录具体路径并把 `success` 降为 `partial`；可选子字段不编造。

## evidence 结构

```json
{
  "page": 3,
  "block": "b012",
  "section": "Methods",
  "kind": "paragraph | caption | table | formula | reference",
  "pages": [3, 4]
}
```

至少包含 `page` 或 `block` 之一；`kind` 标注该证据指向的内容类型。

## uncertainty 结构（不确定项）

```json
{
  "id": "p02-b007",
  "type": "unrecognized | missing | ambiguous | conflict | untranslatable",
  "detail": "具体哪一处不确定、为什么",
  "suggestion": "建议人工如何处理"
}
```

`type` 取值：
- `unrecognized`：文字/公式/符号无法识别。
- `missing`：原文缺失或材料残缺。
- `ambiguous`：多义、指代不明、译法有歧义。
- `conflict`：材料内部冲突。
- `untranslatable`：术语无公认译名，暂译并标注。

## glossary 结构（术语表）

```json
{
  "term": "randomized controlled trial",
  "translation": "随机对照试验",
  "first_location": "p01-b003",
  "note": "可选：译法依据或变体"
}
```

`term` 用原文标准形式；同义变体在 `note` 记录，译名必须一致。

## status 取值与含义

| 值 | 含义 |
|---|---|
| `success` | 完整产出，覆盖任务要求，可回到原文定位 |
| `partial` | 产出部分结果；在 `status_reason` 说明缺什么 |
| `unable` | 能读输入但无法产出有效结果；说明卡点 |
| `refused` | 材料缺失或条件不允许；说明缺什么、可接管位置 |

## change_log 结构

```json
{"step":"segment","id":"p04-b001","before":"原始切分","after":"修正后的切分","reason":"跨页段接续"}
```

记录分段修正、术语回填、译文修正等任何改变原文边界的操作，保证结果可复核。
