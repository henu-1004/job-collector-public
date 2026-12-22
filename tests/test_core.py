import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.gate import evaluate_gate  # noqa: E402
from core.models import RawJob  # noqa: E402
from core.normalize import (  # noqa: E402
    classify_category,
    classify_exp,
    deadline_passed,
    is_dev_category,
    normalize_company,
    normalize_job,
    normalize_region,
    parse_deadline,
)
from core.skills import compile_matchers, label_map, load_skill_tags  # noqa: E402


class SkillTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tags = load_skill_tags(ROOT / "config" / "skills.json")
        cls.matchers = compile_matchers(cls.tags)
        cls.labels = label_map(cls.tags)

    def _extract(self, text):
        from core.skills import extract_skills

        return extract_skills(text, self.matchers)

    def test_java_does_not_match_javascript(self):
        self.assertEqual(self._extract("JavaScript, TypeScript, React"), ["javascript", "typescript", "react"])
        self.assertIn("java", self._extract("Java/Spring Boot 백엔드"))

    def test_spring_boot_and_spring(self):
        found = self._extract("Java, Spring Boot(우대), JPA, MySQL, AWS, Docker")
        self.assertEqual(found, ["java", "spring", "spring-boot", "jpa", "mysql", "docker", "aws"])

    def test_korean_aliases(self):
        found = self._extract("자바 스프링부트 백엔드 개발")
        self.assertIn("java", found)
        self.assertIn("spring-boot", found)


class NormalizeTest(unittest.TestCase):
    def test_parse_deadline(self):
        self.assertEqual(parse_deadline(None, "rolling"), (None, "상시", "ROLLING"))
        self.assertEqual(parse_deadline(None, None), (None, "미기재", "UNKNOWN"))
        self.assertEqual(parse_deadline("2026-12-31T14:59:59Z"), ("2026-12-31T23:59:59+09:00", "2026-12-31", "FIXED"))
        self.assertEqual(parse_deadline("2027-03-31T23:59:59"), ("2027-03-31T23:59:59+09:00", "2027-03-31", "FIXED"))
        self.assertEqual(parse_deadline("9999-12-31"), (None, "상시", "ROLLING"))
        self.assertEqual(parse_deadline("2026-12-31"), ("2026-12-31T23:59:59+09:00", "2026-12-31", "FIXED"))
        self.assertEqual(parse_deadline("채용시 마감"), (None, "상시", "ROLLING"))

    def test_classify_exp(self):
        self.assertEqual(classify_exp("신입", "백엔드 개발자"), "신입")
        self.assertEqual(classify_exp("NEW_CAREER", "사원"), "신입·경력")
        self.assertEqual(classify_exp("CAREER", "개발자"), "경력")
        self.assertEqual(classify_exp(None, "JAVA 백엔드 개발자, 부산, 2명"), "미기재")
        self.assertEqual(classify_exp(None, "2027년 하반기 신입 공채"), "신입")
        self.assertEqual(classify_exp(None, "백엔드 개발자 (신입/경력)"), "신입·경력")
        self.assertEqual(classify_exp(None, "채용형인턴 모집"), "인턴")
        self.assertEqual(classify_exp(None, "백엔드 경력사원 채용"), "경력")
        self.assertEqual(classify_exp("1~3년", "개발자"), "1~3년")
        self.assertEqual(classify_exp("irrelevant", "개발자"), "신입·경력")

    def test_region(self):
        self.assertEqual(normalize_region("대한민국 부산광역시 연제구 양연로 3"), "부산")
        self.assertEqual(normalize_region("전북특별자치도 군산시 외항로 82"), "전북")
        self.assertEqual(normalize_region("서울특별시 중구 소공로 94"), "서울")
        self.assertEqual(normalize_region("경기도 성남시 판교"), "경기")
        self.assertEqual(normalize_region("재택근무"), "재택")
        self.assertEqual(normalize_region(None), "미기재")
        self.assertEqual(normalize_region("대한민국 경상북도 포항시 남구"), "경북")

    def test_category(self):
        self.assertEqual(classify_category("JAVA 백엔드 개발자, 부산, 2명"), "백엔드")
        self.assertEqual(classify_category("프론트엔드 개발자"), "프론트엔드")
        self.assertEqual(classify_category("마케팅 담당자 채용"), "비개발")
        self.assertEqual(classify_category("AI 서비스 엔지니어 (신입~3년)"), "AI/ML")
        self.assertTrue(is_dev_category("백엔드"))
        self.assertFalse(is_dev_category("비개발"))
        self.assertTrue(is_dev_category("미분류", ["java"]))

    def test_company_norm(self):
        self.assertEqual(normalize_company("(주)컨테인어스"), "컨테인어스")
        self.assertEqual(normalize_company("주식회사 지씨"), "지씨")

    def test_normalize_job_and_carry_first_seen(self):
        tags = load_skill_tags(ROOT / "config" / "skills.json")
        matchers = compile_matchers(tags)
        labels = label_map(tags)
        raw = RawJob(
            source="greeting-ats",
            source_job_id="greeting:oci:1",
            company="OCI",
            title="[OCI정보통신] Java 백엔드 개발자 채용",
            url="https://oci.career.greetinghr.com/ko/o/1",
            deadline_raw="2026-12-31T14:59:59Z",
            deadline_kind="fixed",
            region_raw="서울특별시 중구 소공로 94",
            exp_hint="신입",
            stack_raw="Spring Boot, MySQL",
            extra={"job_id": "greeting-oci-1"},
        )
        job = normalize_job(raw, today="2026-12-22", skill_matchers=matchers, skill_labels=labels)
        self.assertEqual(job.job_id, "greeting-oci-1")
        self.assertEqual(job.first_seen, "2026-12-22")
        self.assertEqual(job.deadline_now, "2026-12-31")
        self.assertEqual(job.region, "서울")
        self.assertEqual(job.exp_tier, "신입")
        self.assertEqual(job.category, "백엔드")
        self.assertIn("java", job.skills)
        self.assertIn("spring-boot", job.skills)
        self.assertFalse(deadline_passed(job, "2026-12-22"))
        self.assertTrue(deadline_passed(job, "2027-01-01"))


class GateTest(unittest.TestCase):
    def test_zero_blocks(self):
        self.assertFalse(evaluate_gate(0, 0).allowed)
        self.assertFalse(evaluate_gate(0, 100).allowed)

    def test_first_run_allows(self):
        self.assertTrue(evaluate_gate(3, 0).allowed)

    def test_drop_more_than_half_blocks(self):
        self.assertFalse(evaluate_gate(4, 10).allowed)
        self.assertFalse(evaluate_gate(49, 100).allowed)

    def test_half_or_more_allows(self):
        self.assertTrue(evaluate_gate(5, 10).allowed)
        self.assertTrue(evaluate_gate(10, 10).allowed)
        self.assertTrue(evaluate_gate(15, 10).allowed)


if __name__ == "__main__":
    unittest.main()
