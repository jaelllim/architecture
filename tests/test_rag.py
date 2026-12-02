import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from src.rag import Corpus, ModelUnavailable, chat, generate
from src.service import handle


class RAGTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        (root / "official").mkdir()
        docs = [dict(id="test-scholarship", category="장학", title="가상 시험 장학 안내", url="https://example.invalid/s", period="지난 시험 학기", historical=True),
                dict(id="test-academic", category="학사", title="가상 시험 휴학 안내", url="https://example.invalid/a", period="시험 자료", historical=False)]
        (root / "sources.json").write_text(json.dumps(docs))
        (root / "official/test-scholarship.txt").write_text("가상 시험 장학금은 신청서와 시험 계획서를 제출한다.")
        (root / "official/test-academic.txt").write_text("가상 시험 휴학 신청은 포털에서 신청 내역을 입력하고 승인 여부를 확인한다.")
        self.corpus = Corpus(root)

    def answer(self, question, conditions, chunks):
        sid = chunks[0]["id"]
        return dict(status="answered", answer="시험 응답", questions=[], checklist=[dict(text="시험 항목", source_id=sid)], source_ids=[sid])

    def test_category_filter_excludes_other_field(self):
        hits = self.corpus.search("신청 제출", "장학")
        self.assertTrue(hits)
        self.assertTrue(all(c["document"]["category"] == "장학" for c in hits))

    def test_citations_are_attached_from_retrieved_metadata(self):
        result = chat(dict(question="휴학 신청", category="학사"), self.corpus, self.answer)
        self.assertEqual(result["sources"][0]["url"], "https://example.invalid/a")

    def test_historical_warning_does_not_depend_on_model(self):
        result = chat(dict(question="장학 신청", category="장학"), self.corpus, self.answer)
        self.assertIn("지난 공지", result["answer"])

    def test_fabricated_citation_is_rejected(self):
        def bad(*args):
            return dict(status="answered", answer="가짜 답", questions=[], checklist=[], source_ids=["invented"])
        with self.assertRaises(ModelUnavailable):
            chat(dict(question="장학 신청"), self.corpus, bad)

    def test_checklist_requires_its_own_valid_source(self):
        def bad(*args):
            result = self.answer(*args)
            result["checklist"][0]["source_id"] = "invented"
            return result
        with self.assertRaises(ModelUnavailable):
            chat(dict(question="장학 신청"), self.corpus, bad)

    def test_no_evidence_does_not_call_model(self):
        def forbidden(*args):
            self.fail("Model must not be called without evidence")
        result = chat(dict(question="xyzzyq"), self.corpus, forbidden)
        self.assertEqual(result["status"], "insufficient_evidence")

    def test_missing_model_is_not_fake_success(self):
        with patch.dict(os.environ, {}, clear=True), self.assertRaises(ModelUnavailable):
            generate("장학 신청", "", self.corpus.search("장학"))

    def test_api_rejects_malformed_json(self):
        self.assertEqual(handle("POST", "/chat", b"{")[0], 400)

    def test_api_limits_request_size(self):
        self.assertEqual(handle("POST", "/chat", b"x"*10001)[0], 413)

    def test_api_reports_model_not_configured(self):
        with patch.dict(os.environ, {}, clear=True), patch("src.service.corpus", return_value=self.corpus):
            status, body = handle("POST", "/chat", json.dumps({"question": "장학 신청"}).encode())
        self.assertEqual(status, 503)
        self.assertIn("설정", body["error"])

    def test_unknown_personal_conditions_never_grant_eligibility(self):
        def unsafe(*args):
            result = self.answer(*args)
            result.update(answer="신청 가능합니다", questions=["필수 조건을 충족했나요?"])
            return result
        result = chat(dict(question="장학금에 저도 신청할 수 있나요?"), self.corpus, unsafe)
        self.assertEqual(result["status"], "needs_clarification")
        self.assertNotIn("신청 가능합니다", result["answer"])
        self.assertEqual(result["checklist"], [])

    def test_document_exception_removes_irrelevant_upload_step(self):
        self.corpus.docs[1]["no_documents_topics"] = ["일반 휴학"]
        def unsafe(*args):
            result = self.answer(*args)
            sid = result["source_ids"][0]
            result["checklist"] = [dict(text="포털에 신청", source_id=sid), dict(text="서류 스캔 업로드", source_id=sid)]
            return result
        result = chat(dict(question="일반 휴학 신청 절차", category="학사"), self.corpus, unsafe)
        self.assertEqual([item["text"] for item in result["checklist"]], ["포털에 신청"])

    def test_abstention_does_not_present_unrelated_citations_as_evidence(self):
        def abstain(*args):
            result = self.answer(*args)
            result.update(status="insufficient_evidence", answer="확인할 수 없습니다.")
            return result
        result = chat(dict(question="장학 신청"), self.corpus, abstain)
        self.assertEqual(result["sources"], [])
        self.assertEqual(result["checklist"], [])
        self.assertIn("담당 부서", result["answer"])
