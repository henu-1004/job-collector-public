import json
import unittest
from pathlib import Path

from core import public_export

ROOT = Path(__file__).resolve().parent.parent


class PublicExportTest(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads((ROOT / "config" / "source-registry.json").read_text(encoding="utf-8"))
        self.live = json.loads((ROOT / "data" / "jobs_live.json").read_text(encoding="utf-8"))

    def test_registry_declares_public_web_flag_for_every_source(self):
        sources = self.registry.get("sources", [])
        self.assertTrue(sources)
        for s in sources:
            self.assertIsInstance(s.get("public_web"), bool, f"{s.get('id')} missing public_web")
            if s["public_web"]:
                self.assertTrue(s.get("public_web_basis"), f"{s.get('id')} missing public_web_basis")
                self.assertTrue(s.get("enabled"), f"{s.get('id')} public_web but disabled")
        self.assertTrue(self.registry.get("public_web_policy", {}).get("reviewed_at"))

    def test_public_sources_exclude_ambiguous_or_prohibited_sources(self):
        allowed = public_export.load_public_sources(ROOT / "config" / "source-registry.json")
        # 호출별 재배포 금지(랠릿·나인하이어) / 약관 불명확(마이다스)은 공개 화면에서 제외
        for excluded in ("rallit", "ninehire-ats", "midas-recruiter"):
            self.assertNotIn(excluded, allowed)
        # 약관상 재배포가 허용·허용추정인 소스만 포함
        self.assertIn("greeting-ats", allowed)
        self.assertIn("data-go-kr", allowed)

    def test_to_public_job_keeps_only_whitelisted_fields(self):
        raw = self.live["items"][0]
        view = public_export.to_public_job(raw)
        self.assertIsNotNone(view)
        self.assertEqual(set(view.keys()), set(public_export.PUBLIC_FIELDS))
        for leaked in ("content_hash", "extra", "process", "stack", "source_job_id", "group", "employment_type"):
            self.assertNotIn(leaked, view)

    def test_to_public_job_drops_non_http_url(self):
        self.assertIsNone(public_export.to_public_job({"url": "javascript:alert(1)"}))
        self.assertIsNone(public_export.to_public_job({"url": ""}))

    def test_build_payload_filters_to_public_sources(self):
        allowed = public_export.load_public_sources(ROOT / "config" / "source-registry.json")
        payload = public_export.build_public_payload(self.live, allowed)
        self.assertEqual(payload["kind"], "public_jobs")
        self.assertEqual(payload["item_count"], len(payload["items"]))
        self.assertTrue(payload["items"])
        got = {it["source"] for it in payload["items"]}
        self.assertTrue(got.issubset(allowed), f"non-public source leaked: {got - allowed}")
        for it in payload["items"]:
            self.assertEqual(set(it.keys()), set(public_export.PUBLIC_FIELDS))


if __name__ == "__main__":
    unittest.main()
