from bedrock_agentcore.runtime import BedrockAgentCoreApp

from app.domain.models import SignSpecification


runtime = BedrockAgentCoreApp()


def get_analyzer():
    # Keep model and tool initialization off the health-check startup path.
    from app.agent.service import StrandsIntakeAnalyzer

    if not hasattr(get_analyzer, "instance"):
        get_analyzer.instance = StrandsIntakeAnalyzer()
    return get_analyzer.instance


@runtime.entrypoint
def analyze_intake(payload: dict) -> dict:
    source_summary = payload.get("source_summary")
    if not isinstance(source_summary, str) or len(source_summary.strip()) < 20:
        raise ValueError("source_summary must be a string containing at least 20 characters")

    current_payload = payload.get("current_specifications") or []
    current_specifications = [SignSpecification.model_validate(item) for item in current_payload]
    clarification = payload.get("clarification")
    if clarification is not None and not isinstance(clarification, str):
        raise ValueError("clarification must be a string when provided")

    extraction = get_analyzer().analyze(
        source_summary=source_summary,
        current_specifications=current_specifications,
        clarification=clarification,
    )
    return extraction.model_dump(mode="json")


if __name__ == "__main__":
    runtime.run()
