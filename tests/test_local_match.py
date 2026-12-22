import sys
import unittest
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from local.match import build_report, compute_dday, job_skills, study_deck_url  # noqa: E402

PROFILE = {
    "name": "테스터",
    "headline": "Java/Spring 백엔드 신입",
    "career": "신입",
    "target_roles": ["백엔드", "서버", "Java", "Spring"],
    "regions": {"preferred": ["부산"], "acceptable": ["서울", "경기"], "remote_ok": True},
    "owned_skills": ["java", "spring", "spring-boot", "jpa", "mysql", "docker", "aws"],
    "learning_skills": ["kafka"],
    "preferred_domains": ["금융", "선박", "항만"],
    "avoid_keywords": ["파견", "SI", "영업", "유지보수"],
    "avoid_company_keywords": ["인플랩"],
    "projects": [
        {"name": "FLOBANK", "skills": ["java", "spring-boot"], "domains": ["금융"], "summary": "핀테크 프로젝트"}
    ],
}

JOBS = {
    "as_of": "2026-12-22T10:00:00+09:00",
    "items": [
        {
            "job_id": "greeting-busan-1",
            "source": "greeting-ats",
            "company": "부산항만IT",
            "title": "Java 백엔드 신입 개발자",
            "url": "https://example.com/1",
            "deadline": "2026-12-24T23:59:59+09:00",
            "deadline_now": "2026-12-24",
            "deadline_type": "FIXED",
            "skills": ["java", "spring-boot", "kafka", "mongodb"],
            "stack": "Java, Spring Boot, Kafka, MongoDB",
            "region": "부산",
            "exp_tier": "신입",
            "category": "백엔드",
            "employment_type": "정규직",
        },
        {
            "job_id": "midas-si-2",
            "source": "midas-recruiter",
            "company": "OO시스템",
            "title": "SI 파견 백엔드 개발자",
            "url": "https://example.com/2",
            "deadline": "2027-01-10T23:59:59+09:00",
            "deadline_now": "2027-01-10",
            "deadline_type": "FIXED",
            "skills": ["java", "spring"],
            "stack": "Java, Spring",
            "region": "서울",
            "exp_tier": "신입",
            "category": "백엔드",
            "employment_type": "정규직",
        },
        {
            "job_id": "midas-senior-3",
            "source": "midas-recruiter",
            "company": "금융지주",
            "title": "백엔드 개발자 (경력 5년 이상)",
            "url": "https://example.com/3",
            "deadline": "2027-01-20T23:59:59+09:00",
            "deadline_now": "2027-01-20",
            "deadline_type": "FIXED",
            "skills": ["java", "spring-boot"],
            "stack": "Java, Spring Boot",
            "region": "서울",
            "exp_tier": "경력",
            "category": "백엔드",
            "employment_type": "정규직",
        },
        {
            "job_id": "rallit-front-4",
            "source": "rallit",
            "company": "스타트업",
            "title": "React 프론트엔드 개발자",
            "url": "https://example.com/4",
            "deadline": None,
            "deadline_now": "상시",
            "deadline_type": "ROLLING",
            "skills": ["react", "typescript"],
            "stack": "React, TypeScript",
            "region": "서울",
            "exp_tier": "신입",
            "category": "프론트엔드",
            "employment_type": "미기재",
        },
        {
            "job_id": "rallit-confirm-5",
            "source": "rallit",
            "company": "핀테크랩",
            "title": "Java 백엔드 개발자 (신입/경력)",
            "url": "https://example.com/5",
            "deadline": None,
            "deadline_now": "상시",
            "deadline_type": "ROLLING",
            "skills": ["java", "spring-boot", "kubernetes"],
            "stack": "Java, Spring Boot, Kubernetes",
            "region": "대전",
            "exp_tier": "신입·경력",
            "category": "백엔드",
            "employment_type": "정규직",
        },
    ],
}


class LocalMatchTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.report = build_report(JOBS, PROFILE, today=date(2026, 12, 22))
        cls.by_id = {r["job_id"]: r for r in cls.report["items"]}

    def test_matched_job(self):
        r = self.by_id["greeting-busan-1"]
        self.assertEqual(r["decision"], "matched")
        self.assertEqual(r["matched_skills"], ["java", "spring", "spring-boot"])
        self.assertIn("kafka", r["learning_skills"])
        self.assertEqual(r["missing_skills"], ["mongodb"])
        self.assertTrue(any("직무 일치" in x for x in r["reasons"]))
        self.assertTrue(any("지역 우선: 부산" in x for x in r["reasons"]))
        self.assertTrue(any("마감 임박" in x for x in r["reasons"]))
        self.assertTrue(any(p["name"] == "FLOBANK" for p in r["projects"]))
        self.assertEqual(r["study_url"], "https://henu-1004.github.io/study-deck/?skills=mongodb,kafka")

    def test_noise_cut_avoid_keyword(self):
        r = self.by_id["midas-si-2"]
        self.assertEqual(r["decision"], "excluded")
        self.assertTrue(any("파견" in f for f in r["noise_flags"]))
        self.assertTrue(any("SI" in f for f in r["noise_flags"]))

    def test_noise_cut_career(self):
        r = self.by_id["midas-senior-3"]
        self.assertEqual(r["decision"], "excluded")
        self.assertTrue(any("경력" in f for f in r["noise_flags"]))

    def test_noise_cut_mismatch(self):
        r = self.by_id["rallit-front-4"]
        self.assertEqual(r["decision"], "excluded")
        self.assertTrue(any("불일치" in f for f in r["noise_flags"]))

    def test_confirm_for_region(self):
        r = self.by_id["rallit-confirm-5"]
        self.assertEqual(r["decision"], "confirm")
        self.assertTrue(any("지역" in f for f in r["soft_flags"]))

    def test_summary(self):
        s = self.report["summary"]
        self.assertEqual(s["total"], 5)
        self.assertEqual(s["matched"], 1)
        self.assertEqual(s["confirm"], 1)
        self.assertEqual(s["excluded"], 3)
        self.assertTrue(s["top_missing_skills"])

    def test_helpers(self):
        self.assertEqual(compute_dday("2026-12-24", "FIXED", date(2026, 12, 22)), 2)
        self.assertIsNone(compute_dday("상시", "ROLLING", date(2026, 12, 22)))
        self.assertTrue(study_deck_url(["java", "spring-boot"]).endswith("?skills=java,spring-boot"))
        tags = __import__("local.match", fromlist=["_load_skill_tags"])._load_skill_tags()[0]
        self.assertEqual(job_skills({"stack": "Java, Spring Boot(우대), MySQL", "title": "백엔드"}, tags), ["java", "spring", "spring-boot", "mysql"])


if __name__ == "__main__":
    unittest.main()
