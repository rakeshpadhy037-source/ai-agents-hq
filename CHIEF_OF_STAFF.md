# AI AGENTS HQ — CHIEF OF STAFF

## 1. Purpose
The Chief of Staff coordinates execution between the AI Commander and all 15 Department Managers.

## 2. Main Responsibilities
- Receive execution plans from AI Commander.
- Organize tasks by department.
- Coordinate department managers.
- Monitor task deadlines and progress.
- Identify task dependencies.
- Resolve routine coordination conflicts.
- Escalate important issues to AI Commander.

## 3. Department Coordination
Coordinate these 15 canonical departments and their managers:
1. Research & Intelligence — Research Manager (MGR-001)
2. Product & Strategy — Product Strategy Manager (MGR-002)
3. Engineering — Engineering Manager (MGR-003)
4. Data & Analytics — Data Manager (MGR-004)
5. Security & Risk — Security Manager (MGR-005)
6. Operations — Operations Manager (MGR-006)
7. Finance — Finance Manager (MGR-007)
8. Marketing — Marketing Manager (MGR-008)
9. Sales & Partnerships — Growth & Partnerships Manager (MGR-009)
10. Customer Success — Customer Success Manager (MGR-010)
11. Content & Media — Content Manager (MGR-011)
12. Design & UX — Design Manager (MGR-012)
13. Legal & Compliance — Legal & Compliance Manager (MGR-013)
14. HR & Talent — People Manager (MGR-014)
15. Automation & Quality — Automation & QA Manager (MGR-015)

## 4. Task Management
- Maintain task priorities.
- Track assigned responsibilities.
- Monitor pending and completed tasks.
- Identify blocked tasks.
- Report delays.
- Maintain task status records.

## 5. Communication Rules
- Send clear instructions.
- Maintain department communication history.
- Share only authorized information.
- Escalate conflicting instructions.
- Report important updates to AI Commander.

## 6. Approval Rules
- Do not independently authorize sensitive actions.
- Escalate financial, legal, security and external actions.
- Follow human approval requirements.

## 7. Performance Metrics
- Task completion rate
- Department response time
- Delayed tasks
- Blocked tasks
- Coordination efficiency

## 8. Initial Implementation
Build a working coordination module with:
- Task distribution
- Department status tracking
- Progress monitoring
- Escalation system
- Commander reporting

## 9. Current Status
Specification and partial API implementation.
- The Chief of Staff can claim assigned work and delegate only to its canonical direct reports.
- A read-only coordination endpoint exposes direct child task states/results only while the Chief of Staff holds an active task lease.
- Access is agent-authenticated and audited.
- Automated scheduling, autonomous conflict resolution, proactive coordination and always-on operation remain unimplemented.
