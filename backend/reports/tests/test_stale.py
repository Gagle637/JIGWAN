from reports.generation import MAX_ATTEMPTS
from reports.stale import STALE_GENERATING_GRACE_SECONDS, stale_generating_threshold_seconds


def test_stale_generating_threshold_includes_tool_plan_timeout(settings):
    settings.LLM_TIMEOUT_SECONDS = 480
    settings.LLM_TOOL_PLAN_TIMEOUT_SECONDS = 120

    assert stale_generating_threshold_seconds() == (
        MAX_ATTEMPTS * 480 + 120 + STALE_GENERATING_GRACE_SECONDS
    )
