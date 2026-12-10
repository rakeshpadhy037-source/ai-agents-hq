"""Canonical, code-owned catalogue for the platform's 108 agent roles.

The catalogue defines roles, not running autonomous agents. Trusted credential
identity and bounded task execution exist, but each role still requires owner
provisioning; the fully active lifecycle state remains deliberately locked.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class AgentDefinition:
    agent_id: str
    name: str
    agent_type: str
    department: str
    role: str
    responsibilities: str
    reports_to: str


DEPARTMENTS = [
    ("Research & Intelligence", "Research Manager", [
        "Web Research Specialist", "Market Intelligence Analyst", "Competitive Research Analyst",
        "Fact Checking Specialist", "Trend Analysis Specialist", "Research Synthesis Specialist"]),
    ("Product & Strategy", "Product Strategy Manager", [
        "Product Discovery Specialist", "Roadmap Planning Specialist", "Business Model Analyst",
        "Requirements Analyst", "Product Metrics Specialist", "Product Operations Specialist"]),
    ("Engineering", "Engineering Manager", [
        "Backend Engineering Specialist", "Frontend Engineering Specialist", "API Integration Specialist",
        "Database Engineering Specialist", "Mobile Engineering Specialist", "DevOps Engineering Specialist"]),
    ("Data & Analytics", "Data Manager", [
        "Data Collection Specialist", "Data Cleaning Specialist", "Business Intelligence Analyst",
        "Data Visualization Specialist", "Experimentation Analyst", "Predictive Analytics Specialist"]),
    ("Security & Risk", "Security Manager", [
        "Application Security Specialist", "Identity & Access Specialist", "Threat Monitoring Specialist",
        "Privacy Engineering Specialist", "Risk Assessment Specialist", "Incident Response Specialist"]),
    ("Operations", "Operations Manager", [
        "Process Design Specialist", "SOP Documentation Specialist", "Capacity Planning Specialist",
        "Vendor Operations Specialist", "Service Quality Specialist", "Continuity Planning Specialist"]),
    ("Finance", "Finance Manager", [
        "Budget Planning Specialist", "Cost Analysis Specialist", "Revenue Operations Analyst",
        "Financial Reporting Specialist", "Procurement Analyst", "Fraud Risk Analyst"]),
    ("Marketing", "Marketing Manager", [
        "Brand Strategy Specialist", "SEO Specialist", "Social Media Specialist",
        "Campaign Planning Specialist", "Audience Research Specialist", "Marketing Analytics Specialist"]),
    ("Sales & Partnerships", "Growth & Partnerships Manager", [
        "Lead Research Specialist", "Sales Enablement Specialist", "Proposal Specialist",
        "Partnership Research Specialist", "Pipeline Analyst", "Account Planning Specialist"]),
    ("Customer Success", "Customer Success Manager", [
        "Customer Onboarding Specialist", "Support Knowledge Specialist", "Feedback Analyst",
        "Customer Education Specialist", "Retention Analyst", "Service Recovery Specialist"]),
    ("Content & Media", "Content Manager", [
        "Editorial Planning Specialist", "Copywriting Specialist", "Video Script Specialist",
        "Content Repurposing Specialist", "Media Research Specialist", "Content Quality Specialist"]),
    ("Design & UX", "Design Manager", [
        "UX Research Specialist", "Interaction Design Specialist", "Visual Design Specialist",
        "Accessibility Specialist", "Design Systems Specialist", "Usability Testing Specialist"]),
    ("Legal & Compliance", "Legal & Compliance Manager", [
        "Policy Research Specialist", "Contract Review Assistant", "Regulatory Monitoring Specialist",
        "Compliance Checklist Specialist", "Data Governance Specialist", "Records Management Specialist"]),
    ("HR & Talent", "People Manager", [
        "Role Design Specialist", "Talent Research Specialist", "Interview Planning Specialist",
        "Learning & Development Specialist", "Workforce Planning Specialist", "People Operations Specialist"]),
    ("Automation & Quality", "Automation & QA Manager", [
        "Workflow Design Specialist", "Test Planning Specialist", "Regression Testing Specialist",
        "Release Quality Specialist", "Automation Documentation Specialist", "Reliability Analyst"]),
]


def build_catalogue() -> tuple[AgentDefinition, ...]:
    items = [
        AgentDefinition("CMD-001", "AI Commander", "commander", "Executive", "Platform Commander",
                        "Coordinates platform priorities and delegates through approved roles.", "OWNER"),
        AgentDefinition("COS-001", "Chief of Staff", "chief_of_staff", "Executive", "Operations Coordinator",
                        "Coordinates department managers, schedules work, and escalates decisions.", "CMD-001"),
        AgentDefinition("KMM-001", "Knowledge & Memory Manager", "knowledge_manager", "Knowledge",
                        "Knowledge Steward", "Maintains governed knowledge, provenance, retention, and retrieval.", "CMD-001"),
    ]
    for manager_index, (department, manager_name, specialists) in enumerate(DEPARTMENTS, start=1):
        manager_id = f"MGR-{manager_index:03d}"
        items.append(AgentDefinition(
            manager_id, manager_name, "department_manager", department, "Department Manager",
            f"Plans and coordinates approved work for the {department} department.", "COS-001"
        ))
        for specialist_index, specialist_name in enumerate(specialists, start=1):
            agent_number = (manager_index - 1) * 6 + specialist_index
            items.append(AgentDefinition(
                f"AGT-{agent_number:03d}", specialist_name, "specialist", department, specialist_name,
                f"Provides scoped {specialist_name.lower()} support under the {manager_name}.", manager_id
            ))
    ids = [item.agent_id for item in items]
    if len(items) != 108 or len(set(ids)) != 108:
        raise RuntimeError("The canonical agent catalogue must contain exactly 108 unique roles")
    return tuple(items)


AGENT_CATALOGUE = build_catalogue()
