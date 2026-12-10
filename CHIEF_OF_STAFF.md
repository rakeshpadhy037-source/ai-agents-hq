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
Coordinate all 15 departments:
1. Research & Strategy
2. Product & Project
3. Engineering
4. AI & Data
5. Design & UX
6. Content & Communication
7. Marketing & Growth
8. Sales & Partnerships
9. Customer Success & Support
10. Finance & Accounting
11. HR & Talent
12. Legal & Compliance
13. Security & Risk
14. Operations & Automation
15. Quality Assurance & Analytics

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
