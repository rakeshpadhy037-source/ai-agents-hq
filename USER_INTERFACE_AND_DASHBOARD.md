# AI AGENTS HQ — USER INTERFACE AND DASHBOARD

## Purpose
Provide a responsive, mobile-friendly owner console for managing the 108-role platform.

## Implemented Owner Console
- Owner first-time bootstrap and sign-in.
- Overview with role, credential, task and audit metrics.
- Agent Directory with search, status filtering, credential provisioning/rotation, pause and resume controls.
- Task assignment, task status/result review, and owner cancellation.
- Knowledge record creation and soft archival.
- Exact permission grant creation/revocation.
- Short-lived sensitive-action approval creation and inventory.
- Recent audit-event review.
- Security and production-readiness notes.

## Navigation
- Overview
- Agent Directory
- Tasks & Delegation
- Knowledge Base
- Security

## Design Requirements
- Mobile-first responsive layout.
- Android browser compatibility.
- Professional dark interface with accessible controls and clear status indicators.
- Dynamic values rendered safely as text/escaped content.

## Integration
- The console is served by FastAPI from the same origin, so owner cookies and CSRF protection work without cross-origin configuration.
- The root GitHub Pages copy is a static preview only; it cannot authenticate without a configured backend.
- All owner mutations send the CSRF token in the X-CSRF-Token header.

## Not Yet Implemented
- AI Commander chat/planning interface.
- Workflow builder and automation schedules.
- Notifications, reports/analytics exports, settings and account recovery.
- Real-time worker health/heartbeat and full agent performance dashboards.
