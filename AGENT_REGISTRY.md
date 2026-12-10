# AI AGENTS HQ — AGENT REGISTRY

## Purpose
Maintain the official registry of all 108 AI agent roles.

## Official Structure
- 1 AI Commander
- 1 Chief of Staff
- 1 Knowledge & Memory Manager
- 15 Department Managers
- 90 Specialist Agents

Total: 108 Agents

## Registry Information
Each agent record must contain:
- Agent ID
- Agent Name
- Department
- Role
- Responsibilities
- Required Skills
- Assigned Manager
- Permissions
- Status
- Version

## Agent ID Format
- CMD-001: AI Commander
- COS-001: Chief of Staff
- KMM-001: Knowledge & Memory Manager
- MGR-001 to MGR-015: Department Managers
- AGT-001 to AGT-090: Specialist Agents

## Agent Status
- Planned
- Configured
- Testing
- Active
- Paused
- Retired

## Registry Rules
1. Never remove an approved agent role without authorization.
2. Every agent must have a unique ID.
3. Every specialist must belong to one department.
4. Every department manager must report to the Chief of Staff.
5. All agents must follow AI Commander policies.
6. Permissions must follow least-privilege principles.
7. Changes must be documented and versioned.

## Implementation Status
Registry structure and database integration implemented.
Owner-controlled provisioning, revocation and lifecycle controls implemented.
Fully active lifecycle state remains locked; the catalogue is not a live 108-agent workforce.


## Canonical catalogue implementation
The backend catalogue now materializes all 108 role IDs and validates the exact composition. Fifteen departments each have one manager and six specialist roles. Department names and role definitions are maintained in `backend/app/agent_catalog.py`.
The database registry stores lifecycle status and version metadata. All entries begin as `planned`. Trusted credential identity and bounded task execution are implemented; general tool registration, broad autonomous execution and the fully active lifecycle state remain disabled.


## Trusted identity implementation status
Owner-only credential provisioning and revocation are implemented. Credentials are displayed once, stored only as SHA-256 digests, expire within 1–90 days, and resolve identity from the registry rather than caller-supplied actor IDs. Provisioning changes a role to `configured`; pause/resume and revocation are owner-controlled. The `active` status is intentionally unavailable until broader runtime validation.
