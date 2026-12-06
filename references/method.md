# Method and product boundary

## Problem setting

The manuscript has already been accepted. Rejecting it, asking for a complete
rewrite, or silently replacing it with a new article is outside the workflow.
The editor needs actionable entry points into a dense AI-generated draft.

The method therefore separates the scope of understanding from the scope of
intervention: contextual understanding may be broad, while every visible edit
must remain local and minimal.

## Expression validity and charitable interpretation

Judge what the source actually expresses. Recoverable authorial intent is an
aid to choosing a repair, not evidence that the original expression is sound.
An understandable topic or emotional impression does not by itself establish
that the source's wording and relations hold.

Normal reading can resolve ellipsis, idiom and figurative language through
context; it need not demand literal possibility or explicit statement of every
relation. Distinguish that from silently replacing a core action, changing an
object or property, supplying an important relation without textual support,
or overlooking a contradiction to make the passage work. Report the concrete
fault rather than treating conversational tone, unfamiliar wording or multiple
meanings as faults in themselves.

Minimality constrains the edit, not the scope of judgment. Read enough of the
sentence, adjacent sentences or paragraph to identify a fault before selecting
the smallest sufficient replacement. A repair involving a predicate or clause
relation does not automatically become structural rewriting.

Preserve the author's information, position and valid expressive choices.
Respect for tone and rhetoric does not exempt a language fault, and repairing
one need not preserve the rhetorical device that carries it. Do not pursue
formalization, conversationalization or a blacklist of stereotypical AI words.

The internal reason should identify the source expression and its specific
incompatibility within the sentence or context. Labels such as awkward,
empty or AI-like are insufficient alone. The replacement must repair that
fault rather than merely supply a different fluent phrase. Apply these
principles within the same first-pass judgment, without requiring per-passage
paraphrases. Run one direct-review pass by default. Additional review is a
human-directed task decision, not an automatic response to suspected omissions
or low finding counts. It must not be used to suppress earlier findings.

Keep known manuscript faults outside the production prompt. Prioritize
reducing omissions; do not tighten reporting merely because earlier runs
produced acceptable false positives. Evaluate recall against independently
marked omissions across writing styles, using separate tuning and evaluation
samples. A higher edit count alone does not establish completeness.

## Default and optional intervention

### Direct repair

The red layer is prescriptive only when the intended proposition is recoverable
and the repair does not require new facts or a new authorial choice. It focuses
on semantic language failures that ordinary surface checking often misses:

- agent, action, and object mismatch;
- unclear reference or scope;
- collocation and modification failure;
- parallel items at incompatible levels;
- connective logic that does not express the actual relation;
- near-synonym stacking and abstract-noun accumulation;
- mechanical repetition or emphasis with no semantic function;
- claim strength distorted by generated wording.

Exact glyph placement is a presentation preference, not an acceptance gate for
direct repair. When the model's original span is exact in the extracted page
text but PDF glyph order prevents reliable underlining, preserve the edit as a
right-margin comment with the complete original and correction. This fallback
must not relax the requirement that the original span occur on the stated page.

### Consistency exposure (optional, experimental)

The yellow layer is disabled by default because its semantic clustering is less
stable than direct repair and can add substantial review noise. Enable it only
when the editor explicitly wants a consistency-attention layer.

When enabled, the yellow layer is descriptive. AI generation can produce individually
plausible labels without maintaining a stable discourse object. The model may
therefore identify a candidate cluster, but it must not decide which label is
canonical. Human judgment is required because a broad-to-specific role change
may be either an error or a deliberate distinction.

## De-AI significance

This workflow removes AI symptoms by repairing semantic instability, not by
simulating statistical markers of human prose. It does not vary sentence length
for its own sake, inject colloquialism, add personal anecdotes, or replace a
list of stereotypical AI words.

The method cannot solve content thinness, fabricated evidence, formulaic book
architecture, absent experience, or lack of authorial position. Those require
content development, structural editing, deletion, or rewriting.

It is not an AI detector. Human writing can contain the same defects, and a
clean result does not establish human authorship.

## Current implementation status

The independent package preserves the direct-repair behavior established in the
full-book experiment while removing dependencies on the general
`editor-review` package. Local consistency highlighting remains available as an
explicit opt-in experiment. The package currently targets horizontal,
text-layer Chinese PDFs. Scanned pages and complex vertical or multi-column
layouts require a separate text-recovery stage and are intentionally outside
version 0.3.

主审返回的结构有效修改全部保留，不再追加模型复核或助手主观筛选，不删除或改写已检出项。用户决定是否采用；页面覆盖、结构、原文锚定及交付完整性校验仍保留。
