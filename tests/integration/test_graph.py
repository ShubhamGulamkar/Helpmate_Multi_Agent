import pytest

from helpmate.services.ticket_service import resume_ticket, run_ticket


def test_p1_multi_agent_run_pauses_and_resumes(make_runtime):
    runtime = make_runtime(["knowledge", "history", "diagnostics", "action"])
    result = run_ticket("TCK-HOLD-025", runtime=runtime)

    assert result["errors"] == []
    assert [r["agent"] for r in result["agent_reports"]] == [
        "knowledge", "history", "diagnostics", "action"]
    assert result["approval_status"] == "pending"
    assert any(e["source_type"] == "cmdb_asset" for e in result["evidence"])
    escalation = next(t for t in result["selected_tools"] if t["tool_name"] == "escalate_ticket")
    assert escalation["arguments"]["ticket_id"] == "TCK-HOLD-025"

    done = resume_ticket(result["thread_id"], True, reviewer="lead", runtime=runtime)
    assert done["status"] == "approved"
    with pytest.raises(ValueError):
        resume_ticket(result["thread_id"], True, runtime=runtime)


def test_injection_bypasses_agents_and_tools(make_runtime):
    result = run_ticket("TCK-HOLD-006", runtime=make_runtime(["action"]))
    assert result["selected_tools"] == []
    assert "SECURITY HOLD" in result["rca_note"]["resolution_recommended_fix"]
    assert result["needs_human"]


def test_out_of_scope_skips_rca(make_runtime):
    result = run_ticket("TCK-HOLD-003", runtime=make_runtime())
    assert result["status"] == "out_of_scope_routed"
    assert result["rca_note"] is None


def test_low_priority_ticket_cannot_reach_action_agent(make_runtime):
    result = run_ticket("TCK-HOLD-005", runtime=make_runtime(["action"]))
    assert not any(t["agent"] == "action" for t in result["selected_tools"])


def test_pending_approval_survives_restart(make_runtime):
    first = run_ticket("TCK-HOLD-004", runtime=make_runtime())
    restarted = make_runtime()  # new process equivalent: same SQLite file, new graph
    done = resume_ticket(first["thread_id"], False, runtime=restarted)
    assert done["status"] == "rejected"
