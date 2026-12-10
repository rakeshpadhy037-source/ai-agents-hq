# AI AGENTS HQ — TASK MANAGEMENT

## Purpose
Manage tasks assigned to the 108 AI agent roles.

## Task Lifecycle
1. Task Received
2. Task Analysis
3. Task Planning
4. Department Assignment
5. Agent Assignment
6. Execution
7. Quality Review
8. Approval
9. Completion
10. Reporting

## Task Information
Every task should contain:
- Task ID
- Task Title
- Description
- Priority
- Assigned Department
- Assigned Agent
- Created Date
- Deadline
- Current Status
- Completion Report

## Priority Levels
- Critical
- High
- Medium
- Low

## Task Status
- Pending
- Assigned
- In Progress
- Under Review
- Awaiting Approval
- Completed
- Failed
- Cancelled

## Assignment Rules
1. AI Commander defines major objectives.
2. Chief of Staff coordinates task distribution.
3. Department Managers assign specialist agents.
4. Specialists execute authorized tasks.
5. Results are reviewed before completion.
6. Failed tasks must include an error report.

## Human Approval
Sensitive actions require human approval.
No agent may perform unauthorized external actions.

## Implementation Status
Backend task management is implemented for the bounded agent runtime.
- Owners can create, list and cancel tasks assigned to registered roles.
- Authenticated agents can claim, heartbeat, complete, fail and delegate tasks.
- Claims use five-minute renewable leases and a three-attempt ceiling with expired-lease recovery.
- Delegation is enforced against the canonical direct-report hierarchy.
- Parent completion is blocked while child tasks are unresolved; owner cancellation cascades to pending/claimed descendants.
- Priority levels, deadlines, review queues and a general workflow scheduler are not yet implemented.
