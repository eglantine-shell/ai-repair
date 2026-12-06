---
name: ai-manuscript-repair
description: Repair accepted Chinese AI-generated manuscripts through understanding-based minimal language edits, with optional local consistency highlighting. Use when a manuscript cannot be rejected or broadly rewritten, and the editor needs an annotated PDF plus a page/original/corrected Markdown list. Do not use for general proofreading, AI detection, factual review, structural editing, or stylistic humanization.
---

# AI Manuscript Repair

## Workspace paths

In the `Editor-Skills` workspace, read source manuscripts only from
`input/ai-manuscript-repair/`, keep intermediate run data under
`.work/ai-manuscript-repair/<run-id>/`, and place final `<run-id>.pdf` and
`<run-id>.md` directly under `output/ai-manuscript-repair/`, without run or book
subfolders. Use the intermediate run folder's name (book, date, page range,
etc.) as the filename; add a descriptive suffix only to distinguish versions.
Internal tools
may emit generic names, but rename them only at the delivery boundary. Do not
create an `input` or `output` directory inside this skill folder.

## Language judgment standard

语言审校判断标准：
审校目标是尽可能完整地发现原稿中实际存在的文字、词语、语法、搭配、修饰、指代、逻辑及标点问题，不是筛选少量最显眼、最严重或最容易修改的问题。
1. 意思可以理解不等于表达正确。判断原文实际呈现的表达；不得先在理解过程中自动补字、改搭配、理顺关系，再以修复后的意思认定原文正确。上下文用于判断原文是否成立、选择修复方向，不得先将原句解释成一个更合理的命题，再据此认定原文没有问题。具体语言故障不得因“能理解”“不影响阅读”“可以这样解释”而放过。
2. 区分正常理解与替原文修补。正常省略、惯用表达和修辞可以依靠语境理解，不要求所有关系都明说，也不要求修辞按字面成立。若必须替换核心动作、改变对象或性质、补入原文没有依据的重要关系，或忽略前后冲突，表达才成立，则不能以“意思可以理解”为由放过。口语、省略、修辞、个人习惯、多义用法本身不是错误，也不是豁免依据。不机械标记某个字词、关联词、重复形式或特殊句式；必须指出它们在具体语境中造成的缺陷。
3. 不按严重程度或主观修改必要性筛选。轻微、局部问题同样报告；不得以“不值得改”“不值得打断阅读”“避免增加编辑负担”为由略过。模型不替人工编辑控制工作量。
4. 问题成立后选择一种符合上下文、准确且改动最小的修复方案，直接给出改文。改法不唯一不影响报告；不得因此降低判断确定性、放弃修改或改成询问作者。不得用“作者意图不明”“建议斟酌”“建议优化表达”等空泛话回避具体修复。有多种合理解释时采用最符合上下文、干预原意最小的方案，不凭空增添信息、改变观点或重写原句。
5. 最小修改只限制改动幅度，不限制检出数量或判断范围。应在足以判断的整句、相邻句或段落范围内检查，确定故障后再选最小修改范围；不得为了避免较大改动，把判断提前收缩到孤立字词，也不得因修复涉及谓语或分句关系就将其视为超出语言修复范围。能换字词就不改分句，能局部调整就不重写整句、整段。不设数量目标、上限或密度限制；一页或一句可以有多处独立问题，发现一处后继续检查其余文字。只有完成检查且确无问题时才返回空列表。
6. 主审返回的结构合法检出项全部进入交付，不再进行语言复核、主观删减或改写；技术校验只检查来源、页面完整性、格式、原文定位及批注完整性。

具体检查依据：
- 字词与搭配：错别字、漏字、衍字、词义与语境冲突；动词能否支配宾语，修饰语能否描述中心语，数量与单位是否匹配。
- 语义角色与句法：谁执行动作、谁承受动作、谁产生结果是否错位；必要成分是否缺失，句式是否杂糅，分句是否错误共用主语或谓语。
- 修饰与指代：修饰范围是否错接；指代是否对象缺失、多个对象竞争或前后冲突。不能仅因出现代词而报告。
- 并列与比较：列举项层级、类别和结构是否对应；比较对象与比较属性是否匹配。
- 逻辑与标点：因果、条件、转折、递进等关系及作用范围是否成立；标点是否造成错误分组、连接、停顿或范围。
- 重复与修辞：是否确有成分冗余、语义冲突、比喻对应错位或论断强度失真，不因词语重复、表达陌生或使用修辞本身报错。
reason 简要说明原文具体表达了什么、何处与上下文或句内关系不相容。“生硬”“空泛”“不自然”“像AI”不能单独构成问题依据；不要求问题严重，不展开长篇分析。corrected_text 必须修复所指出的故障，而不只是换成另一种顺口说法。

## Preserve first-pass findings

Publish every structurally valid language finding. Prioritize reducing
omissions; acceptable false positives from earlier runs are not a reason to
shrink coverage or suppress findings. Never add a reject/revise reviewer or
assistant-authored curation step. Do not remove or rewrite findings because they appear
stylistic, doubtful, unnecessary, or false positives; the user makes that
decision. Do not apply historical suppression lists to a new run. Technical
checks for page coverage, response schema, source identity, exact anchoring,
and PDF annotation completeness remain required. Technical failures must be
reported explicitly, not silently discarded. Exact duplicate merging must
preserve the finding and its audit trail.

## Purpose

Turn an accepted but difficult AI-generated manuscript into an editable work
object without rejecting it or rewriting it wholesale. Judge the content and
relations actually expressed in the source using enough
surrounding context. Use recoverable authorial intent to choose the smallest
defensible repair, not to excuse a defective original.

This is a distinct workflow, not a mode of general editorial review. Its
default pass targets a recurring AI-generation failure:

- locally fluent sentences whose semantic roles, relations, or wording fail
  under close reading;

An experimental optional pass can expose locally plausible but unstable names
for the same role, object, process, or concept. Do not enable it unless the
user asks for consistency highlighting or explicitly accepts that extra layer.

Read [references/method.md](references/method.md) when changing the review
criteria, output contract, or boundary between direct repair and optional
consistency highlighting.

## Workflow

Run direct minimal repair by default: judge whether the source expression
holds in its page and neighboring context, then use recoverable intent to
choose executable original/corrected pairs. All judgment takes place within
one direct-review pass by default; do not require passage-by-passage
paraphrases. Any additional review must be explicitly requested by the human
editor for that task. Do not add a pass automatically because of suspected
omissions, low finding counts, or an unmet requested minimum. Keep known
manuscript faults and editor answers out of the production prompt.

Local semantic consistency is opt-in. When requested, find likely same-referent
naming or role drift, but do not choose a preferred form or propose a
correction. Enable it with `--include-consistency`.

Do not set a target count or density cap. A clean page may have no edits; when
the optional pass is enabled, a genuinely unstable page may have many marks.

An explicit user-requested direct-edit minimum overrides the default absence
of a count target. Use `--min-edits-per-page N` for that run only; it changes
the direct prompt and cache version, with no upper cap. Preserve every returned
finding. Do not split or invent faults to meet the minimum, or retry a completed
language review solely because its count is lower. Record actual per-page
counts and every shortfall in the run summary rather than claiming compliance.

## Output contract

Create exactly these editor-facing deliverables from the same structured run:

- `<run-id>.pdf`: preserve the source PDF page order and page count. Show
  direct edits as red underlines with the complete `修改为：……` stored in the
  annotation. If exact glyph placement fails but the original text is present
  in the extracted page text, fall back to a right-margin comment containing
  the complete `原句：……` and `修改为：……`; do not fail the page or batch.
  When and only when consistency highlighting is enabled, show
  every occurrence of each candidate as a yellow highlight with no contents,
  title, popup note, canonical form, or proposed edit.
- `<run-id>.md`: contain only `页码 | 原句 | 修改`.

Keep model reasons, prompt versions, hashes, failures, and provider metadata in
the run directory. Never expose those audit details in the PDF or Markdown.

## Judgment boundaries

Direct edits may repair wording, grammar, semantic-role mismatch, unclear
reference, false connective logic, mixed comparison levels, mechanical
repetition, empty emphasis, and other local language failures when the intended
meaning is sufficiently clear.

Do not add facts, strengthen claims, change the author's position, reorganize
paragraphs, invent a personal voice, or rewrite for elegance. When several
local repairs are possible, choose the one best supported by context with
the least intervention; multiple possible repairs do not justify omission.

When the optional consistency pass is enabled, yellow marks are deliberately
non-prescriptive. Include broad-to-specific role shifts when an editor may
reasonably need to decide whether the distinction is deliberate. Exclude normal
pronouns, defined short/full forms, and ordinary lexical variation that does
not destabilize a fixed role or concept.

## Run

The package is self-contained and does not import `editor-review`.

```bash
python -m venv .venv
.venv/bin/python -m pip install -e '.[test]'
.venv/bin/ai-manuscript-repair input.pdf --output-dir output
```

The command requires an authenticated Codex installation available to the
`openai-codex` SDK. Omit `--pages` for the complete book; use a value such as
`--pages 1-3,8` only for a bounded validation run.

Only add the experimental yellow consistency layer when it is explicitly
wanted:

```bash
.venv/bin/ai-manuscript-repair input.pdf --output-dir output --include-consistency
```

## Completion checks

Before delivery, require:

- every requested page has a completed direct-review record;
- every accepted direct edit copies exact extracted page text; use a precise
  red underline when glyph placement succeeds and a right-margin comment when
  it does not;
- the output PDF page count equals the selected source scope;
- every red annotation contains the full correction and no audit reason;
- every margin comment contains the full original and correction and no audit
  reason;
- Markdown has only the three required columns;
- a rendered sample confirms red underlines are legible.

When consistency highlighting is enabled, additionally require every yellow
occurrence to copy exact source text and be precisely placed; every yellow
annotation must have no `/Contents` or `/T` entry, and the rendered sample must
confirm that the highlights are legible.

Never treat successful placement as proof that a language judgment is correct.
The professional editor retains every accept/reject and standardization
decision.
