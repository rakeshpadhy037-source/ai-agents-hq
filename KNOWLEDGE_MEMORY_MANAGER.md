# AI AGENTS HQ — KNOWLEDGE & MEMORY MANAGER

## 1. Purpose
Manage shared knowledge, project information, approved decisions and authorized agent memories across AI Agents HQ.

## 2. Main Responsibilities
- Store approved project knowledge.
- Organize information by category.
- Maintain agent-specific memory.
- Maintain shared department knowledge.
- Retrieve relevant information for authorized agents.
- Track knowledge updates.
- Prevent duplicate and outdated records.

## 3. Knowledge Categories
- Project documentation
- Business knowledge
- Technical documentation
- Department knowledge
- Agent instructions
- Approved decisions
- Workflow documentation
- Research findings

## 4. Memory Types
- Shared platform memory
- Department memory
- Individual agent memory
- Task context memory
- Long-term project memory

## 5. Memory Management Rules
- Store only relevant information.
- Record the source of important information.
- Track creation and update timestamps.
- Preserve approved historical decisions.
- Allow authorized corrections.
- Follow data retention policies.

## 6. Retrieval Workflow
1. Receive information request.
2. Verify agent permissions.
3. Search relevant knowledge.
4. Retrieve matching records.
5. Provide source references.
6. Record access where appropriate.

## 7. Security and Privacy
- Enforce role-based access.
- Protect confidential information.
- Never expose credentials or API keys.
- Respect user deletion requests.
- Restrict sensitive memory access.
- Maintain audit records.

## 8. Integration
- AI Commander
- Chief of Staff
- 15 Department Managers
- 90 Specialist Agents
- Database
- Knowledge Base
- Task Management System

## 9. Initial Implementation
Build:
- Knowledge repository
- Memory record management
- Search and retrieval
- Permission checks
- Knowledge update history

## 10. Current Status
Specification and governed knowledge API implementation.
- Owners can create, list, search and archive knowledge records; owner search can include confidential active records.
- `KMM-001` has an authenticated, read-only retrieval endpoint with lexical search and category filtering.
- Agent retrieval is limited to active public/internal records; confidential and archived records are excluded.
- Reads are audited and results are bounded to 100 records per request.
- The native Android owner app includes a Knowledge tab to search, review and create records with public/internal/confidential sensitivity.
- Semantic/vector retrieval, embeddings, automatic memory extraction, per-agent memory spaces, deduplication and retention automation remain unimplemented.
