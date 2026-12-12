# HelpMate Data Model

## 1. Development Tickets

File: tickets.csv

Primary key:
- ticket_id

Important fields:
- case_id
- created_at
- requester_id
- department
- channel
- category
- affected_system
- priority
- subject
- description
- status
- assignee_id
- resolution_code
- resolution
- time_to_resolve_hours
- reopened
- sla_breached
- csat

The case_id field is nullable.

When populated, case_id identifies a linked escalated
problem/RCA case.

## 2. Held-Out Tickets

File: heldout_tickets.csv

Held-out tickets are reserved for evaluation.

They must not be included in the development retrieval index
or used as historical resolution evidence.

## 3. Resolution Notes

Directory: resolved_notes/

Each resolution note includes:
- note identifier
- ticket_id
- case_id
- summary
- affected scope and environment
- diagnosis and root cause
- resolution or recommended fix
- verification
- preventive action
- references

Each generated resolution note links to an actual development
ticket through ticket_id.

Case ID is copied from the linked ticket. It is not invented.

## 4. Knowledge Base

Directory: kb/

Contains internal troubleshooting articles.

These articles are indexed separately from held-out tickets.

## 5. Synthetic Data Disclaimer

All generated tickets, resolution notes, and knowledge-base
articles are synthetic examples created for the HelpMate
Agentic AI assessment.

They do not represent verified production incidents,
actual customer records, or independently validated root causes.
