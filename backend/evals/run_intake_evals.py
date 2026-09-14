import json
import os
from pathlib import Path
from time import perf_counter
from app.agent.service import StrandsIntakeAnalyzer


def main():
    cases = json.loads((Path(__file__).parent / "intake_cases.json").read_text(encoding="utf-8"))
    model = os.getenv("BEDROCK_MODEL_ID", "us.amazon.nova-lite-v1:0")
    analyzer = StrandsIntakeAnalyzer(model)
    results, passed, checks = [], 0, 0
    for case in cases:
        expected_rows = case.get("expected_items")
        if expected_rows is None:
            expected_rows = [{"sign_family": case["expected_family"], **case["expected_fields"]}]
        started = perf_counter()
        count = 1 + sum(len(row) for row in expected_rows)
        checks += count
        try:
            extraction = analyzer.analyze(source_summary=case["brief"])
            actual_rows = [item.model_dump(mode="json") for item in extraction.sign_items]
            case_checks = {"item_count": len(actual_rows) == len(expected_rows)}
            mismatches = {}
            for index, expected_row in enumerate(expected_rows):
                actual = actual_rows[index] if index < len(actual_rows) else {}
                for field, expected in expected_row.items():
                    key = f"item_{index+1}.{field}"
                    case_checks[key] = actual.get(field) == expected and index < len(actual_rows)
                    if not case_checks[key]:
                        mismatches[key] = {"expected": expected, "actual": actual.get(field)}
            passed += sum(case_checks.values())
            result = {"name":case["name"],"seconds":round(perf_counter()-started,3),"checks":case_checks,"mismatches":mismatches}
        except Exception as error:
            result = {"name":case["name"],"seconds":round(perf_counter()-started,3),"error":type(error).__name__}
        results.append(result)
        print(json.dumps(result), flush=True)
    print(json.dumps({"model":model,"score":passed/checks if checks else 0,"passed":passed,"checks":checks,"cases":results},indent=2))
    if passed != checks:
        raise SystemExit("Intake evaluation contains incorrect required fields")


if __name__ == "__main__":
    main()
