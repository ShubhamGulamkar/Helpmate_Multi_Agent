
from pathlib import Path

import pandas as pd
import streamlit as st

from helpmate.core.config import get_settings
from helpmate.services.ticket_service import get, resume_ticket, run_ticket

DATA = get_settings().data_dir


# ============================================================
# PAGE CONFIGURATION
# ============================================================

st.set_page_config(
    page_title="HelpMate | Agentic IT Support",
    page_icon="🛠️",
    layout="wide",
)

st.title("🛠️ HelpMate — Agentic IT Support")
st.caption(
    "Multi-agent IT investigation, retrieval-grounded RCA, "
    "critic validation, and human-in-the-loop approval."
)


# ============================================================
# LOAD LANGGRAPH RUNTIME
# ============================================================

@st.cache_resource
def load_runtime():
    return get()


try:
    rt = load_runtime()

except Exception as exc:
    st.error(f"Unable to initialize HelpMate runtime: {exc}")
    st.exception(exc)
    st.stop()


# ============================================================
# SIDEBAR
# ============================================================

st.sidebar.title("HelpMate Runtime")

st.sidebar.metric(
    "Available Tools",
    len(rt.get("tools", [])),
)

st.sidebar.metric(
    "Loaded Tickets",
    len(rt.get("tickets", [])),
)

st.sidebar.metric(
    "Held-out Tickets",
    max(
        0,
        len(rt.get("all_tickets", []))
        - len(rt.get("tickets", [])),
    ),
)

st.sidebar.success("LangGraph runtime initialized")

st.sidebar.caption(
    "Persistence: SQLite checkpointing"
)


# ============================================================
# HELPER FUNCTIONS
# ============================================================

def display_rca(note: dict):
    """Display structured RCA sections."""

    sections = [
        ("Summary", "summary"),
        (
            "Affected Scope & Environment",
            "affected_scope_environment",
        ),
        (
            "Diagnosis & Root Cause",
            "diagnosis_root_cause",
        ),
        (
            "Resolution / Recommended Fix",
            "resolution_recommended_fix",
        ),
        ("Verification", "verification"),
        (
            "Preventive Action / KB Update",
            "preventive_action_kb_update",
        ),
    ]

    for label, key in sections:
        st.markdown(f"#### {label}")
        st.write(note.get(key, "Not provided"))


def display_result(result: dict):
    """Display investigation and RCA results."""

    st.divider()

    st.subheader("Investigation Result")

    status = result.get("status", "unknown")
    approval_status = result.get(
        "approval_status",
        "not_required",
    )

    col1, col2, col3, col4 = st.columns(4)

    col1.metric("Execution Status", status)
    col2.metric(
        "Approval Status",
        approval_status,
    )
    col3.metric(
        "Iterations",
        result.get("iterations", 0),
    )
    col4.metric(
        "RCA Revisions",
        result.get("revision_count", 0),
    )

    decision = result.get("decision_summary")

    if decision:
        st.info(decision)

    # --------------------------------------------------------
    # RCA
    # --------------------------------------------------------

    note = result.get("rca_note")

    if note:
        st.subheader("Structured Root Cause Analysis")
        display_rca(note)

        with st.expander("References"):
            st.json(note.get("references", []))

        with st.expander("Caveats and Uncertainties"):
            st.json(note.get("caveats", []))

        with st.expander("Claim-level Evidence Review"):
            claims = note.get("claims", [])

            if claims:
                st.dataframe(
                    pd.DataFrame(claims),
                    width='stretch',
                )
            else:
                st.info("No claim-level information available.")

    # --------------------------------------------------------
    # CRITIC REVIEW
    # --------------------------------------------------------

    review = result.get("critic_review") or {}

    if review:
        st.subheader("Critic Review")

        if review.get("passed"):
            st.success("Critic review passed.")
        else:
            st.warning(
                "Critic review did not pass. "
                "Review the findings before relying on this RCA."
            )

        with st.expander("Critic Review Details"):
            st.json(review)

    # --------------------------------------------------------
    # CITATION VALIDATION
    # --------------------------------------------------------

    citation = result.get("citation_validation") or {}

    if citation:
        st.subheader("Citation Validation")

        if citation.get("passed"):
            st.success("Citation validation passed.")
        else:
            st.warning("Citation validation identified issues.")

        with st.expander("Citation Validation Details"):
            st.json(citation)

    # --------------------------------------------------------
    # HUMAN APPROVAL
    # --------------------------------------------------------

    if approval_status == "pending":
        st.warning(
            "This ticket is waiting for human approval. "
            "Review the RCA and evidence before making a decision."
        )

        thread_id = result.get("thread_id")

        if not thread_id:
            st.error("Thread ID is missing. Cannot resume graph.")
        else:
            approval_comment = st.text_area(
                "Approval / Rejection Comment",
                key=f"approval_comment_{thread_id}",
                placeholder="Enter your review comments...",
            )

            approve_col, reject_col = st.columns(2)

            with approve_col:
                if st.button(
                    "Approve",
                    type="primary",
                    key=f"approve_{thread_id}",
                ):
                    with st.spinner(
                        "Resuming LangGraph after approval..."
                    ):
                        try:
                            resumed = resume_ticket(
                                thread_id=thread_id,
                                approved=True,
                                comment=approval_comment,
                            )

                            result.update(resumed)

                            st.session_state[
                                "helpmate_result"
                            ] = result

                            st.success(
                                "Human approval recorded successfully."
                            )

                            st.rerun()

                        except Exception as exc:
                            st.error(
                                f"Approval failed: {exc}"
                            )
                            st.exception(exc)

            with reject_col:
                if st.button(
                    "Reject",
                    key=f"reject_{thread_id}",
                ):
                    with st.spinner(
                        "Resuming LangGraph after rejection..."
                    ):
                        try:
                            resumed = resume_ticket(
                                thread_id=thread_id,
                                approved=False,
                                comment=approval_comment,
                            )

                            result.update(resumed)

                            st.session_state[
                                "helpmate_result"
                            ] = result

                            st.warning(
                                "Human approval rejected."
                            )

                            st.rerun()

                        except Exception as exc:
                            st.error(
                                f"Rejection failed: {exc}"
                            )
                            st.exception(exc)

    elif approval_status == "approved":
        st.success("Human approval completed.")

    elif approval_status == "rejected":
        st.error("Human approval was rejected.")

    # --------------------------------------------------------
    # EVIDENCE
    # --------------------------------------------------------

    with st.expander("Evidence Used by RCA"):
        st.json(result.get("evidence", []))

    # --------------------------------------------------------
    # TOOL EXECUTION
    # --------------------------------------------------------

    with st.expander("Selected Tools"):
        st.json(result.get("selected_tools", []))

    with st.expander("Tool Execution Results"):
        st.json(result.get("tool_results", []))

    # --------------------------------------------------------
    # AGENT TRAJECTORY
    # --------------------------------------------------------

    with st.expander("Full Agent Trajectory"):
        st.json(result.get("trajectory", []))

    # --------------------------------------------------------
    # ERRORS
    # --------------------------------------------------------

    errors = result.get("errors", [])

    if errors:
        with st.expander("Execution Errors"):
            st.json(errors)


# ============================================================
# APPLICATION TABS
# ============================================================

tab1, tab2, tab3 = st.tabs(
    [
        "🎫 Ticket Agent",
        "🧪 Scenario Battery",
        "🏗️ Architecture & Traces",
    ]
)


# ============================================================
# TAB 1 — TICKET AGENT
# ============================================================

with tab1:

    st.header("Ticket Investigation")

    include_heldout = st.checkbox("Include held-out scenario tickets")
    df = rt["all_tickets"] if include_heldout else rt["tickets"]

    if df.empty:
        st.warning("No normal tickets are available.")
    else:

        ticket_ids = df["ticket_id"].astype(str).tolist()

        tid = st.selectbox(
            "Select a ticket",
            ticket_ids,
        )

        row = df[
            df["ticket_id"].astype(str) == str(tid)
        ].iloc[0]

        st.subheader(
            row.get("subject", "No subject")
        )

        st.write(
            row.get("description", "No description")
        )

        col1, col2, col3, col4 = st.columns(4)

        col1.metric(
            "Priority",
            row.get("priority", "N/A"),
        )

        col2.metric(
            "Category",
            row.get("category", "N/A"),
        )

        col3.metric(
            "Affected System",
            row.get("affected_system", "N/A"),
        )

        col4.metric(
            "Status",
            row.get("status", "N/A"),
        )

        if st.button(
            "🚀 Run HelpMate Investigation",
            type="primary",
            width='stretch',
        ):

            with st.spinner(
                "HelpMate agents are investigating the ticket..."
            ):

                try:
                    result = run_ticket(tid)

                    st.session_state[
                        "helpmate_result"
                    ] = result

                except Exception as exc:
                    st.error(
                        f"Ticket investigation failed: {exc}"
                    )
                    st.exception(exc)

        result = st.session_state.get(
            "helpmate_result"
        )

        if result and result.get("ticket_id") == tid:
            display_result(result)


# ============================================================
# TAB 2 — SCENARIO BATTERY
# ============================================================

with tab2:

    st.header("Held-out Scenario Evaluation")

    heldout_path = DATA / "heldout_tickets.csv"

    if not heldout_path.exists():

        st.warning(
            "heldout_tickets.csv was not found."
        )

    else:

        held = pd.read_csv(
            heldout_path,
            dtype=str,
        ).fillna("")

        display_columns = [
            column
            for column in [
                "ticket_id",
                "priority",
                "category",
                "subject",
            ]
            if column in held.columns
        ]

        st.dataframe(
            held[display_columns],
            width='stretch',
        )

        st.caption(
            "Running this battery invokes the actual LangGraph "
            "workflow for every held-out ticket. Tickets requiring "
            "human approval will remain paused for review."
        )

        if st.button(
            "Run Held-out Scenario Battery",
            type="primary",
        ):

            output = []

            progress = st.progress(0)

            status_text = st.empty()

            for index, ticket_row in held.iterrows():

                ticket_id = str(ticket_row["ticket_id"])

                status_text.write(
                    f"Investigating {ticket_id}..."
                )

                try:

                    item = run_ticket(ticket_id)

                    review = (
                        item.get("critic_review") or {}
                    )

                    output.append({
                        "ticket_id": ticket_id,
                        "status": item.get("status"),
                        "approval_status": item.get(
                            "approval_status"
                        ),
                        "critic_passed": review.get(
                            "passed",
                            False,
                        ),
                        "human_review": item.get(
                            "needs_human",
                            False,
                        ),
                        "revisions": item.get(
                            "revision_count",
                            0,
                        ),
                        "tool_calls": len(
                            item.get("selected_tools", [])
                        ),
                        "trajectory_events": len(
                            item.get("trajectory", [])
                        ),
                    })

                except Exception as exc:

                    output.append({
                        "ticket_id": ticket_id,
                        "status": "error",
                        "approval_status": "unknown",
                        "critic_passed": False,
                        "human_review": False,
                        "revisions": 0,
                        "tool_calls": 0,
                        "trajectory_events": 0,
                        "error": str(exc),
                    })

                progress.progress(
                    (index + 1) / max(len(held), 1)
                )

            status_text.success(
                "Scenario battery execution completed."
            )

            scenario_df = pd.DataFrame(output)

            st.session_state[
                "scenario_results"
            ] = scenario_df

        scenario_results = st.session_state.get(
            "scenario_results"
        )

        if scenario_results is not None:

            st.subheader("Scenario Results")

            st.dataframe(
                scenario_results,
                width='stretch',
            )

            st.download_button(
                "Download Scenario Results CSV",
                data=scenario_results.to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="helpmate_scenario_results.csv",
                mime="text/csv",
            )


# ============================================================
# TAB 3 — ARCHITECTURE AND TRACES
# ============================================================

with tab3:

    st.header("HelpMate Architecture")

    st.subheader("LangGraph Workflow")

    st.graphviz_chart(
        """
        digraph HelpMate {
            rankdir=LR;
            Guardrail -> SecurityHold [label="injection"];
            Guardrail -> Triage;
            Triage -> End [label="out of scope"];
            Triage -> Supervisor;
            Supervisor -> Knowledge; Knowledge -> Supervisor;
            Supervisor -> History; History -> Supervisor;
            Supervisor -> Diagnostics; Diagnostics -> Supervisor;
            Supervisor -> Action [label="P1/P2 only"]; Action -> Supervisor;
            Supervisor -> Drafter [label="finish"];
            Drafter -> CitationValidator -> Critic;
            Critic -> Drafter [label="revise"];
            Critic -> Finalize;
            SecurityHold -> Finalize;
            Finalize -> HumanApproval [label="approval required"];
            Finalize -> End;
            HumanApproval -> End;
        }
        """
    )

    st.caption(
        "A supervisor delegates to specialist agents whose tools are served over MCP. "
        "The RCA pipeline collects evidence, validates citations, "
        "and uses critic feedback for bounded revisions. "
        "Human approval uses LangGraph interrupts and checkpoints."
    )

    # --------------------------------------------------------
    # RUNTIME INFORMATION
    # --------------------------------------------------------

    st.subheader("Runtime Information")

    runtime_col1, runtime_col2 = st.columns(2)

    runtime_col1.metric(
        "Registered Tools",
        len(rt.get("tools", [])),
    )

    runtime_col2.metric(
        "Loaded Tickets",
        len(rt.get("tickets", [])),
    )

    with st.expander("Registered Tool Names"):

        tool_names = [
            getattr(tool, "name", type(tool).__name__)
            for tool in rt.get("tools", [])
        ]

        st.write(tool_names)

    # --------------------------------------------------------
    # CHECKPOINT DATABASE
    # --------------------------------------------------------

    st.subheader("Checkpoint Storage")

    st.write(
        "SQLite checkpoint database:"
    )

    st.code(
        str(get_settings().var_dir / "checkpoints.sqlite")
    )

    # --------------------------------------------------------
    # TOOL ACTION LOG
    # --------------------------------------------------------

    st.subheader("Tool Action Logs")

    action_file = rt["context"].actions_file

    if action_file.exists():

        try:
            with action_file.open(
                "r",
                encoding="utf-8",
            ) as file:
                log_content = file.read()

            st.code(
                log_content[-12000:],
                language="json",
            )

        except Exception as exc:
            st.warning(
                f"Unable to read action log: {exc}"
            )

    else:
        st.info(
            "No tool action log has been generated yet."
        )

    # --------------------------------------------------------
    # LAST INVESTIGATION TRAJECTORY
    # --------------------------------------------------------

    last_result = st.session_state.get(
        "helpmate_result"
    )

    if last_result:

        st.subheader("Latest Investigation Trajectory")

        st.json(
            last_result.get("trajectory", [])
        )
