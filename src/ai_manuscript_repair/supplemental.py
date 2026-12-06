from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass
import hashlib
import json
from pathlib import Path
from typing import Sequence

from ai_manuscript_repair.models import DirectBatchReview, DirectEdit, DirectPageReview, PagePacket, compact_text
from ai_manuscript_repair.review import (
    CodexReviewer, DirectBatch, _cached_review, direct_instructions,
    direct_prompt_version, validate_direct_review,
)


SUPPLEMENTAL_VERSION = "unmarked-source-supplement-v1"


@dataclass(frozen=True)
class UnmarkedSpan:
    span_id: str
    packet_id: str
    pdf_page_index: int
    text_start: int
    text_end: int
    original_text: str


def source_interval(text: str, original: str, occurrence_index: int = 0) -> tuple[int, int]:
    """Map the package's whitespace-insensitive occurrence to source offsets."""
    if occurrence_index < 0:
        raise ValueError("negative occurrence index")
    offsets = [i for i, char in enumerate(text) if not char.isspace()]
    haystack = "".join(text[i] for i in offsets)
    needle = compact_text(original)
    if not needle:
        raise ValueError("empty source span")
    cursor = 0
    for _ in range(occurrence_index + 1):
        found = haystack.find(needle, cursor)
        if found < 0:
            raise ValueError(f"source occurrence not found: {original!r}")
        cursor = found + 1
    return offsets[found], offsets[found + len(needle) - 1] + 1


def unmarked_spans(packets: Sequence[PagePacket], first_edits: Sequence[DirectEdit]) -> list[UnmarkedSpan]:
    by_id = {p.packet_id: p for p in packets}
    marked: dict[str, list[tuple[int, int]]] = {p.packet_id: [] for p in packets}
    for edit in first_edits:
        packet = by_id[edit.packet_id]
        if edit.pdf_page_index != packet.pdf_page_index:
            raise ValueError("first-pass edit page does not match packet")
        marked[packet.packet_id].append(source_interval(packet.page_text, edit.original_text, edit.occurrence_index))
    result = []
    for packet in sorted(packets, key=lambda p: p.pdf_page_index):
        merged: list[tuple[int, int]] = []
        for start, end in sorted(marked[packet.packet_id]):
            if merged and start <= merged[-1][1]:
                merged[-1] = merged[-1][0], max(merged[-1][1], end)
            else:
                merged.append((start, end))
        cursor = 0
        number = 0
        for start, end in [*merged, (len(packet.page_text), len(packet.page_text))]:
            text = packet.page_text[cursor:start]
            if compact_text(text):
                number += 1
                result.append(UnmarkedSpan(
                    f"{packet.packet_id}-U{number:03d}", packet.packet_id,
                    packet.pdf_page_index, cursor, start, text,
                ))
            cursor = end
    return result


def validate_supplemental(review: DirectBatchReview, batch: DirectBatch, targets: Sequence[UnmarkedSpan]) -> None:
    validate_direct_review(review, batch)
    if len(review.reviews) != len(batch.core_packet_ids):
        raise ValueError("duplicate supplemental page reviews")
    packets = {p.packet_id: p for p in batch.packets}
    for page in review.reviews:
        for edit in page.edits:
            start, end = source_interval(packets[page.packet_id].page_text, edit.original_text, edit.occurrence_index)
            if not any(t.packet_id == page.packet_id and t.text_start <= start and end <= t.text_end for t in targets):
                raise ValueError(
                    f"edit outside allowed unmarked source: {page.packet_id} "
                    f"{edit.original_text!r}, occurrence {edit.occurrence_index}"
                )


def merge_exact_edits(packets: Sequence[PagePacket], edits: Sequence[DirectEdit]) -> tuple[list[DirectEdit], list[dict[str, str]]]:
    by_id = {p.packet_id: p for p in packets}
    seen: dict[tuple[object, ...], DirectEdit] = {}
    merged = []
    duplicates = []
    for edit in edits:
        interval = source_interval(by_id[edit.packet_id].page_text, edit.original_text, edit.occurrence_index)
        key = (edit.packet_id, *interval, edit.corrected_text)
        if key in seen:
            duplicates.append({"duplicate_edit_id": edit.edit_id, "retained_edit_id": seen[key].edit_id})
        else:
            seen[key] = edit
            merged.append(edit)
    return merged, duplicates


def collect_valid_attempts(
    batch: DirectBatch, targets: Sequence[UnmarkedSpan],
    attempts: Sequence[tuple[str, DirectBatchReview]],
) -> tuple[DirectBatchReview, list[dict[str, object]]]:
    """Keep valid findings from technical retries; audit every scope rejection."""
    packets = {p.packet_id: p for p in batch.packets}
    edits = {pid: [] for pid in batch.core_packet_ids}
    audit = []
    for name, response in attempts:
        for page in response.reviews:
            for number, edit in enumerate(page.edits):
                item = {
                    "response": name, "packet_id": page.packet_id, "item_index": number,
                    "original_text": edit.original_text, "corrected_text": edit.corrected_text,
                }
                try:
                    if page.packet_id not in edits:
                        raise ValueError("page outside supplemental core scope")
                    single_batch = DirectBatch(batch.batch_id, batch.review_sha256, (page.packet_id,), batch.packets)
                    single = DirectBatchReview(batch_id=response.batch_id, reviews=[page.model_copy(update={"edits": [edit]})])
                    validate_supplemental(single, single_batch, targets)
                except ValueError as exc:
                    item.update(outcome="excluded_technical", error=str(exc))
                else:
                    edits[page.packet_id].append(edit)
                    item.update(outcome="included")
                audit.append(item)
    return DirectBatchReview(batch_id=batch.batch_id, reviews=[
        DirectPageReview(packet_id=pid, pdf_page_index=packets[pid].pdf_page_index, edits=edits[pid])
        for pid in batch.core_packet_ids
    ]), audit


async def run_supplemental_reviews(
    packets: Sequence[PagePacket], first_edits: Sequence[DirectEdit], output_dir: Path,
    *, model: str = "gpt-5.6-sol", reasoning_effort: str = "medium",
    concurrency: int = 3, batch_size: int = 8, context_pages: int = 1,
    retries: int = 1, min_edits_per_page: int | None = None,
) -> list[DirectBatchReview]:
    if concurrency < 1 or batch_size < 1 or context_pages < 0:
        raise ValueError("invalid supplemental batch/concurrency/context settings")
    output_dir.mkdir(parents=True, exist_ok=True)
    ordered = sorted(packets, key=lambda p: p.pdf_page_index)
    targets = unmarked_spans(ordered, first_edits)
    (output_dir / "unmarked-source-spans.json").write_text(
        json.dumps([asdict(t) for t in targets], ensure_ascii=False, indent=2), encoding="utf-8",
    )
    eligible = {t.packet_id for t in targets}
    cores = [p for p in ordered if p.packet_id in eligible]
    positions = {p.packet_id: i for i, p in enumerate(ordered)}
    instructions = direct_instructions(min_edits_per_page) + (
        "\n\n本次是原稿未标记部分的独立补充检出，不是对已有修改的复核。"
        "只检查 review_spans 中列出的原文片段；pages 提供完整原文和相邻语境，"
        "未列入 review_spans 的文字只能帮助理解，不得为其返回修改。"
        "original_text 必须完整位于同一个允许片段内，不能跨越片段边界。"
        "occurrence_index 仍按完整 page_text 从0计数，不按片段重新计数。"
        "本次不提供已有改文、理由或检出列表；直接用当前审校标准发现允许片段中的问题。"
        "每页检出下限只针对本轮允许检查的文字，不得为凑数重新检查范围之外的文字。"
        "只为 core_packet_ids 中各页返回恰好一条 review，所有实际检出均保留。"
    )
    jobs = []
    for begin in range(0, len(cores), batch_size):
        core = cores[begin:begin + batch_size]
        ids = {p.packet_id for p in core}
        visible_positions = set()
        for p in core:
            i = positions[p.packet_id]
            visible_positions.update(range(max(0, i-context_pages), min(len(ordered), i+context_pages+1)))
        visible = tuple(ordered[i] for i in sorted(visible_positions))
        spans = [t for t in targets if t.packet_id in ids]
        identity = {
            "version": SUPPLEMENTAL_VERSION,
            "base_prompt_version": direct_prompt_version(min_edits_per_page),
            "instructions_sha256": hashlib.sha256(instructions.encode()).hexdigest(),
            "packets": [p.packet_sha256 for p in visible],
            "targets": [asdict(t) for t in spans],
            "core_packet_ids": [p.packet_id for p in core],
            "model": model, "effort": reasoning_effort,
        }
        digest = "sha256:" + hashlib.sha256(json.dumps(identity, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        batch = DirectBatch(
            f"SB-P{core[0].pdf_page_index+1:04d}-P{core[-1].pdf_page_index+1:04d}",
            digest, tuple(p.packet_id for p in core), visible,
        )
        prompt = instructions + "\n\n页面与允许范围：\n" + json.dumps({
            "batch_id": batch.batch_id, "core_packet_ids": batch.core_packet_ids,
            "pages": [{"packet_id": p.packet_id, "pdf_page_index": p.pdf_page_index, "page_text": p.page_text} for p in visible],
            "review_spans": [asdict(t) for t in spans],
        }, ensure_ascii=False, indent=2)
        jobs.append((batch, spans, prompt))
    semaphore = asyncio.Semaphore(concurrency)
    async with CodexReviewer(model=model, reasoning_effort=reasoning_effort, working_directory=output_dir) as reviewer:
        async def one(batch, spans, prompt):
            path = output_dir / batch.batch_id
            path.mkdir(exist_ok=True)
            (path / "batch-manifest.json").write_text(json.dumps({
                "batch_id": batch.batch_id, "review_sha256": batch.review_sha256,
                "core_packet_ids": batch.core_packet_ids,
                "context_packet_ids": [p.packet_id for p in batch.packets],
            }, ensure_ascii=False, indent=2), encoding="utf-8")
            (path / "prompt.txt").write_text(prompt, encoding="utf-8")
            attempt = 0
            last_error = ""
            async def invoke():
                nonlocal attempt, last_error
                attempt += 1
                request = prompt + ("\n上次响应的技术校验失败，请严格修正原文引用或范围：" + last_error if last_error else "")
                response, receipt = await reviewer._run(request, DirectBatchReview)
                (path / f"response-{attempt}.json").write_text(response.model_dump_json(indent=2), encoding="utf-8")
                (path / f"receipt-{attempt}.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2), encoding="utf-8")
                try:
                    validate_supplemental(response, batch, spans)
                except ValueError as exc:
                    last_error = str(exc)
                    (path / f"technical-error-{attempt}.txt").write_text(last_error, encoding="utf-8")
                    raise
                return response, receipt
            async with semaphore:
                response = await _cached_review(
                    cache_path=output_dir / f"{batch.batch_id}.json", review_sha256=batch.review_sha256,
                    response_model=DirectBatchReview, runner=invoke, retries=retries,
                )
                validate_supplemental(response, batch, spans)
                attempts = [
                    (p.name, DirectBatchReview.model_validate_json(p.read_text(encoding="utf-8")))
                    for p in sorted(path.glob("response-*.json"), key=lambda p: int(p.stem.rsplit("-", 1)[1]))
                ]
                if not any(r == response for _, r in attempts):
                    attempts.append(("validated-cache", response))
                response, item_audit = collect_valid_attempts(batch, spans, attempts)
                (path / "technical-item-audit.json").write_text(json.dumps(item_audit, ensure_ascii=False, indent=2), encoding="utf-8")
                (path / "consolidated-response.json").write_text(response.model_dump_json(indent=2), encoding="utf-8")
                print(f"Supplemental completed: {batch.batch_id}, edits={sum(len(p.edits) for p in response.reviews)}", flush=True)
                return response
        outcomes = list(await asyncio.gather(*(one(*job) for job in jobs), return_exceptions=True))
        failures = [
            {"batch_id": jobs[i][0].batch_id, "error": str(result)}
            for i, result in enumerate(outcomes) if isinstance(result, BaseException)
        ]
        if failures:
            (output_dir / "failed-batches.json").write_text(json.dumps(failures, ensure_ascii=False, indent=2), encoding="utf-8")
            raise RuntimeError(f"supplemental review has {len(failures)} failed batches; completed records preserved in {output_dir}")
        (output_dir / "failed-batches.json").unlink(missing_ok=True)
        responses = outcomes
    counts = {p.pdf_page_index + 1: len(p.edits) for r in responses for p in r.reviews}
    status = {
        "version": SUPPLEMENTAL_VERSION, "model": model, "reasoning_effort": reasoning_effort,
        "eligible_span_count": len(targets), "completed_page_count": len(counts),
        "skipped_fully_marked_pages": [p.pdf_page_index+1 for p in ordered if p.packet_id not in eligible],
        "per_page_edit_counts": counts, "edit_count": sum(counts.values()),
        "completed_batches": len(responses),
    }
    (output_dir / "summary.json").write_text(json.dumps(status, ensure_ascii=False, indent=2), encoding="utf-8")
    return responses
