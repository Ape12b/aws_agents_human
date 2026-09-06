import json
from pathlib import Path

from app.agent.service import StrandsIntakeAnalyzer


def main() -> None:
    cases = json.loads((Path(__file__).parent / "intake_cases.json").read_text(encoding="utf-8"))
    analyzer = StrandsIntakeAnalyzer()
    results = []
    passed = 0
    checks = 0
    for case in cases:
        extraction = analyzer.analyze(source_summary=case["brief"])
        specification = extraction.specification.model_dump(mode="json")
        case_checks = {"sign_family": specification["sign_family"] == case["expected_family"]}
        for field, expected in case["expected_fields"].items():
            actual = specification.get(field)
            case_checks[field] = actual == expected
        passed += sum(case_checks.values())
        checks += len(case_checks)
        results.append({
            "name": case["name"],
            "checks": case_checks,
            "summary": extraction.summary,
        })
    score = passed / checks if checks else 0
    print(json.dumps({"score": score, "passed": passed, "checks": checks, "cases": results}, indent=2))
    if score < 0.9:
        raise SystemExit("Intake evaluation score is below 90%")


if __name__ == "__main__":
    main()

