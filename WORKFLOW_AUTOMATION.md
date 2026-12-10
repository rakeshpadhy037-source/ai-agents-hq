# AI AGENTS HQ — WORKFLOW AUTOMATION

## Purpose
Coordinate repeatable workflows across all departments.

## Core Features
- Workflow Creation
- Task Triggers
- Agent Assignment
- Department Coordination
- Task Dependencies
- Automated Status Updates
- Error Handling
- Workflow History

## Workflow Lifecycle
1. Trigger Received
2. Workflow Validated
3. Tasks Generated
4. Agents Assigned
5. Tasks Executed
6. Results Reviewed
7. Workflow Completed

## Automation Rules
- Only authorized workflows can run.
- Sensitive actions require human approval.
- Failed steps must be logged.
- Agents must follow assigned permissions.
- Every workflow must have a unique ID.

## Implementation Status
Partial task/workflow engine implemented.
- Owner-authenticated Commander plan requests create deterministic, non-executing plan drafts and queue a root task for a configured Commander.
- Agents claim assigned tasks using five-minute leases and authenticated heartbeats; retries are bounded to three attempts.
- Delegation is restricted to canonical direct reports. Parent completion waits for unresolved children, and owner cancellation cascades to pending/claimed descendants.
- Owners can inspect nested plan task trees and deterministic roll-ups of recorded results, failures and open tasks.
- Chief of Staff can inspect its direct child work while holding an active lease.
- A general trigger/scheduler, event bus, autonomous planning, durable distributed orchestration, always-on workers and external integrations remain unimplemented.
