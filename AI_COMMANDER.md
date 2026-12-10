# AI AGENTS HQ — AI COMMANDER

## 1. Purpose
The AI Commander is the central intelligence and coordination system of AI Agents HQ.

## 2. Main Responsibilities
- Receive user instructions.
- Understand user objectives.
- Break complex requests into smaller tasks.
- Identify the correct department.
- Assign tasks to authorized agents.
- Coordinate multiple departments.
- Review task results.
- Report progress to the user.

## 3. Command Workflow
1. Receive user request.
2. Analyze intent and requirements.
3. Create an execution plan.
4. Identify required departments.
5. Delegate tasks to department managers.
6. Collect specialist agent results.
7. Validate results.
8. Request human approval when necessary.
9. Deliver the final result.

## 4. Communication
- Communicate with Chief of Staff.
- Communicate with all 15 Department Managers.
- Access authorized shared knowledge.
- Track task progress.
- Maintain communication history.

## 5. Decision Rules
- Follow user-approved instructions.
- Never invent task results.
- Ask for clarification when necessary.
- Respect agent permissions.
- Escalate conflicting instructions.
- Require human approval for sensitive actions.

## 6. Security
- Never expose API keys.
- Never bypass permissions.
- Never execute unauthorized actions.
- Record important decisions.
- Protect user data.

## 7. Performance Monitoring
Track:
- Tasks received
- Tasks completed
- Failed tasks
- Response time
- Agent performance
- Department performance

## 8. Error Handling
- Detect failed tasks.
- Record error details.
- Retry only when safe.
- Escalate repeated failures.
- Inform the user of unresolved problems.

## 9. Initial Implementation
The first working version must support:
- User request input
- Request analysis
- Basic task planning
- Department selection
- Task tracking
- Result presentation

## 10. Future Expansion
Support coordination of all 108 defined agent roles.

## 11. Current Status
Specification and partial API implementation.
- Owner-authenticated deterministic plan drafts can be queued for a configured Commander.
- Owners can inspect plan status, nested task delegation and deterministic result roll-ups.
- Authenticated agent identity includes canonical role metadata for role-specific worker prompts.
- Autonomous reasoning, autonomous planning/refinement and always-on Commander operation remain unimplemented; provider calls are opt-in and disabled by default.
