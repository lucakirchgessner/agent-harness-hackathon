"""Agent harness: a thin, use-case-agnostic operating layer. See concepts/architecture.md."""


def modules():
    """Every module has the same contract: profile(ctx) and check(ctx) return findings."""
    from . import cost, data_quality, knowledge, mission, risk
    return [mission, knowledge, data_quality, risk, cost]
