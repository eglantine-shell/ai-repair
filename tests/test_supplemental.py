import asyncio
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from ai_manuscript_repair.models import (
    DirectBatchReview, DirectEdit, DirectPageReview, Glyph, PagePacket, Rect,
)
from ai_manuscript_repair.review import DirectBatch
from ai_manuscript_repair.supplemental import (
    collect_valid_attempts, merge_exact_edits, run_supplemental_reviews, source_interval,
    unmarked_spans, validate_supplemental,
)


def packet(text):
    return PagePacket(
        packet_id="AMR-P0031", pdf_page_index=30, width=420, height=600,
        page_text=text, packet_sha256="sha256:"+"1"*64,
        glyphs=[Glyph(text=c, rect=Rect(x0=i*10,top=0,x1=i*10+10,bottom=10)) for i,c in enumerate(text)],
    )


def edit(p, text, occurrence=0, corrected="修改", number=1):
    return DirectEdit(
        edit_id=f"DME-{number:05d}", packet_id=p.packet_id, pdf_page_index=p.pdf_page_index,
        original_text=text, occurrence_index=occurrence, corrected_text=corrected,
        category="wording", reason="fixture", rects=[],
    )


class SupplementalTests(unittest.TestCase):
    def test_valid_findings_survive_an_attempt_with_an_out_of_scope_item(self):
        p=packet("甲句。乙句。丙句。")
        batch=DirectBatch("SB","sha256:"+"2"*64,(p.packet_id,),(p,))
        targets=unmarked_spans([p],[edit(p,"甲句")])
        def response(spans):
            return DirectBatchReview(batch_id="SB",reviews=[DirectPageReview(
                packet_id=p.packet_id,pdf_page_index=30,
                edits=[dict(original_text=s,occurrence_index=0,corrected_text=s+"X",category="wording",reason="fixture") for s in spans],
            )])
        merged,audit=collect_valid_attempts(batch,targets,[("attempt-1",response(["乙句","甲句"])),("attempt-2",response(["丙句"]))])
        self.assertEqual([e.original_text for e in merged.reviews[0].edits],["乙句","丙句"])
        self.assertEqual([r["outcome"] for r in audit],["included","excluded_technical","included"])

    def test_unmarked_ranges_use_exact_occurrence_and_merge_overlaps(self):
        p=packet("甲\n乙。丙丁。甲乙。")
        e=edit(p,"甲乙",occurrence=1)
        start,end=source_interval(p.page_text,e.original_text,1)
        targets=unmarked_spans([p],[e])
        self.assertTrue(all(t.text_end<=start or t.text_start>=end for t in targets))
        self.assertIn("甲\n乙", "".join(t.original_text for t in targets))
        self.assertEqual(source_interval(p.page_text,"甲乙",0),(0,3))
        overlapping=[edit(p,"丙丁。甲"),edit(p,"甲乙",occurrence=1)]
        self.assertEqual([t.original_text for t in unmarked_spans([p],overlapping)],["甲\n乙。","。"])

    def test_one_mark_does_not_exclude_the_rest_of_the_sentence(self):
        p=packet("甲乙丙丁。")
        targets=unmarked_spans([p],[edit(p,"乙")])
        self.assertEqual([t.original_text for t in targets],["甲","丙丁。"])
        self.assertEqual(unmarked_spans([p],[])[0].original_text,p.page_text)
        self.assertEqual(unmarked_spans([p],[edit(p,p.page_text)]),[])

    def test_scope_blocks_overlaps_and_context_edits(self):
        p=packet("甲乙。丙丁。")
        targets=unmarked_spans([p],[edit(p,"乙。丙")])
        batch=DirectBatch("SB", "sha256:"+"2"*64,(p.packet_id,),(p,))
        def response(e):
            return DirectBatchReview(batch_id="SB",reviews=[DirectPageReview(
                packet_id=p.packet_id,pdf_page_index=30,
                edits=[e.model_dump(exclude={"edit_id","packet_id","pdf_page_index","rects"})],
            )])
        validate_supplemental(response(edit(p,"丁")),batch,targets)
        with self.assertRaisesRegex(ValueError,"outside allowed"):
            validate_supplemental(response(edit(p,"甲乙")),batch,targets)

    def test_exact_duplicate_merging_keeps_locations_and_alternative_repairs(self):
        p=packet("甲乙。甲乙。")
        edits=[edit(p,"甲乙",number=1),edit(p,"甲乙",number=2),
               edit(p,"甲乙",occurrence=1,number=3),edit(p,"甲乙",corrected="另一改法",number=4)]
        merged,duplicates=merge_exact_edits([p],edits)
        self.assertEqual([e.edit_id for e in merged],["DME-00001","DME-00003","DME-00004"])
        self.assertEqual(duplicates,[{"duplicate_edit_id":"DME-00002","retained_edit_id":"DME-00001"}])

    def test_source_scope_changes_invalidate_supplemental_cache(self):
        p=packet("甲句。乙句。")
        calls=[]
        class FakeReviewer:
            def __init__(self,**kwargs): pass
            async def __aenter__(self): return self
            async def __aexit__(self,*args): pass
            async def _run(self,prompt,model):
                payload=json.loads(prompt.split("页面与允许范围：\n",1)[1])
                calls.append(payload)
                return DirectBatchReview(batch_id=payload["batch_id"],reviews=[DirectPageReview(
                    packet_id=p.packet_id,pdf_page_index=30,
                    edits=[dict(original_text="乙句",occurrence_index=0,corrected_text="乙语",category="wording",reason="fixture")],
                )]),{}
        with tempfile.TemporaryDirectory() as temporary,patch("ai_manuscript_repair.supplemental.CodexReviewer",FakeReviewer):
            out=Path(temporary)
            asyncio.run(run_supplemental_reviews([p],[edit(p,"甲句")],out,min_edits_per_page=5))
            asyncio.run(run_supplemental_reviews([p],[edit(p,"甲句")],out,min_edits_per_page=5))
            self.assertEqual(len(calls),1)
            asyncio.run(run_supplemental_reviews([p],[edit(p,"甲")],out,min_edits_per_page=5))
            self.assertEqual(len(calls),2)
            self.assertEqual(calls[0]["pages"][0]["page_text"],p.page_text)
            self.assertEqual(calls[0]["review_spans"][0]["original_text"],"。乙句。")
            self.assertNotIn("first_edits",calls[0])
            self.assertNotIn("corrected_text",json.dumps(calls[0]))


if __name__=="__main__":
    unittest.main()
