"""
Data schemas for engineering audit.

This module defines all data structures used for:
- Tech debt tracking
- Audit findings
- Regression reports
- Handoff status
"""

from enum import Enum
from typing import List, Dict, Optional, Any
from datetime import datetime
from pydantic import BaseModel, Field


class TechDebtPriority(str, Enum):
    """
    Tech debt priority levels.

    P0: Blocking - Correctness/traceability issues
    P1: High - Stability/maintainability issues
    P2: Medium - Elegance/future extension issues
    P3: Low - Optimization items
    """
    P0 = "P0"  # Blocking: correctness/traceability
    P1 = "P1"  # High: stability/maintainability
    P2 = "P2"  # Medium: elegance/future extension
    P3 = "P3"  # Low: optimization


class TechDebtStatus(str, Enum):
    """Tech debt status."""
    OPEN = "open"
    IN_PROGRESS = "in_progress"
    FIXED = "fixed"
    WONT_FIX = "wont_fix"
    DEFERRED = "deferred"


class FindingCategory(str, Enum):
    """Audit finding categories."""
    ARCHITECTURE = "architecture"
    CODE_QUALITY = "code_quality"
    TESTING = "testing"
    DOCUMENTATION = "documentation"
    CONFIGURATION = "configuration"
    SECURITY = "security"
    PERFORMANCE = "performance"


# ============================================================================
# Tech Debt Models
# ============================================================================

class TechDebtItem(BaseModel):
    """
    Tech debt item for tracking known issues.

    Each item represents a specific technical debt that should be
    tracked, prioritized, and eventually resolved.
    """
    item_id: str = Field(..., description="Unique ID, e.g. TD-001")
    title: str = Field(..., description="Short title")
    priority: TechDebtPriority = Field(..., description="Priority level")
    module: str = Field(..., description="Module path, e.g. services/runner")
    description: str = Field(..., description="Detailed description")
    impact: str = Field(..., description="Impact on system")
    recommended_fix: str = Field(..., description="How to fix")
    status: TechDebtStatus = Field(default=TechDebtStatus.OPEN)
    created_at: datetime = Field(default_factory=datetime.utcnow)
    fixed_at: Optional[datetime] = None
    fixed_in: Optional[str] = Field(None, description="Version/PR where fixed")
    notes: List[str] = Field(default_factory=list)

    class Config:
        use_enum_values = True


class TechDebtRegister(BaseModel):
    """
    Complete tech debt register.

    This is the authoritative list of all known tech debts
    in the system.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(default="1.0.0")
    items: List[TechDebtItem] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)

    def add_item(self, item: TechDebtItem) -> None:
        """Add a tech debt item."""
        self.items.append(item)
        self._update_summary()

    def _update_summary(self) -> None:
        """Update summary counts."""
        self.summary = {
            "total": len(self.items),
            "P0": sum(1 for i in self.items if i.priority == TechDebtPriority.P0.value),
            "P1": sum(1 for i in self.items if i.priority == TechDebtPriority.P1.value),
            "P2": sum(1 for i in self.items if i.priority == TechDebtPriority.P2.value),
            "P3": sum(1 for i in self.items if i.priority == TechDebtPriority.P3.value),
            "open": sum(1 for i in self.items if i.status == TechDebtStatus.OPEN.value),
            "fixed": sum(1 for i in self.items if i.status == TechDebtStatus.FIXED.value),
        }


# ============================================================================
# Audit Finding Models
# ============================================================================

class AuditFinding(BaseModel):
    """
    Single audit finding.

    Represents a specific issue discovered during the engineering audit.
    """
    finding_id: str = Field(..., description="Unique ID, e.g. AF-001")
    category: FindingCategory = Field(..., description="Finding category")
    severity: TechDebtPriority = Field(..., description="Severity level")
    location: str = Field(..., description="File path or module name")
    description: str = Field(..., description="What was found")
    evidence: Optional[str] = Field(None, description="Code snippet or reference")
    recommendation: str = Field(..., description="How to fix")
    related_tech_debt: Optional[str] = Field(None, description="Related TD-XXX ID")

    class Config:
        use_enum_values = True


class EngineeringAuditReport(BaseModel):
    """
    Complete engineering audit report.

    This is the output of the engineering audit process.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    version: str = Field(default="1.0.0")
    auditor: str = Field(default="EngineeringAuditor")
    modules_audited: List[str] = Field(default_factory=list)
    findings: List[AuditFinding] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)
    blocking_items: List[str] = Field(default_factory=list)
    tech_debt_count: int = Field(default=0)

    def add_finding(self, finding: AuditFinding) -> None:
        """Add a finding."""
        self.findings.append(finding)
        self._update_summary()

    def _update_summary(self) -> None:
        """Update summary counts."""
        self.summary = {
            "total_findings": len(self.findings),
            "P0": sum(1 for f in self.findings if f.severity == TechDebtPriority.P0.value),
            "P1": sum(1 for f in self.findings if f.severity == TechDebtPriority.P1.value),
            "P2": sum(1 for f in self.findings if f.severity == TechDebtPriority.P2.value),
            "P3": sum(1 for f in self.findings if f.severity == TechDebtPriority.P3.value),
        }
        self.blocking_items = [
            f.finding_id for f in self.findings
            if f.severity == TechDebtPriority.P0.value
        ]
        self.tech_debt_count = len([
            f for f in self.findings
            if f.severity in [TechDebtPriority.P0.value, TechDebtPriority.P1.value]
        ])


# ============================================================================
# Cleanup Actions
# ============================================================================

class CleanupAction(BaseModel):
    """
    Action item for cleanup.

    Represents a specific cleanup action to be performed.
    """
    action_id: str = Field(..., description="Unique ID, e.g. CA-001")
    finding_id: str = Field(..., description="Related finding ID")
    title: str = Field(..., description="Action title")
    description: str = Field(..., description="What to do")
    file_path: Optional[str] = Field(None, description="Target file")
    automated: bool = Field(default=False, description="Can be automated")
    status: str = Field(default="pending")  # pending, done, skipped
    result: Optional[str] = Field(None, description="Result after execution")


class CleanupActionsReport(BaseModel):
    """
    Report of cleanup actions.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    actions: List[CleanupAction] = Field(default_factory=list)
    summary: Dict[str, int] = Field(default_factory=dict)


# ============================================================================
# Fixture Models
# ============================================================================

class FixtureFile(BaseModel):
    """Single fixture file."""
    path: str = Field(..., description="Relative path from fixtures/")
    file_type: str = Field(..., description="File extension")
    description: str = Field(default="")
    size_bytes: Optional[int] = None


class FixtureGroup(BaseModel):
    """Fixture group (e.g., cad/, logs/, meshes/)."""
    name: str = Field(..., description="Group name")
    description: str = Field(default="")
    files: List[FixtureFile] = Field(default_factory=list)
    supported_steps: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class FixtureManifest(BaseModel):
    """
    Complete fixture manifest.

    Lists all available test fixtures.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    fixture_groups: List[FixtureGroup] = Field(default_factory=list)
    total_files: int = Field(default=0)
    total_size_bytes: int = Field(default=0)
    notes: List[str] = Field(default_factory=list)


# ============================================================================
# Regression Models
# ============================================================================

class RegressionCheckResult(BaseModel):
    """
    Result of a single regression check.
    """
    check_name: str = Field(..., description="Name of the check")
    passed: bool = Field(..., description="Whether check passed")
    compared_artifacts: List[str] = Field(default_factory=list)
    expected_fields: List[str] = Field(default_factory=list)
    actual_fields: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    extra_fields: List[str] = Field(default_factory=list)
    value_mismatches: List[Dict[str, Any]] = Field(default_factory=list)
    notes: str = Field(default="")


class RegressionReport(BaseModel):
    """
    Complete regression test report.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    baseline_version: str = Field(default="unknown")
    current_version: str = Field(default="current")
    results: List[RegressionCheckResult] = Field(default_factory=list)
    blocking_failures: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    passed_count: int = Field(default=0)
    failed_count: int = Field(default=0)

    def add_result(self, result: RegressionCheckResult) -> None:
        """Add a result."""
        self.results.append(result)
        if result.passed:
            self.passed_count += 1
        else:
            self.failed_count += 1
        if not result.passed and result.missing_fields:
            self.blocking_failures.append(result.check_name)


# ============================================================================
# Handoff Models
# ============================================================================

class StepStatus(str, Enum):
    """Step implementation status."""
    COMPLETE = "complete"      # Fully implemented and validated
    PARTIAL = "partial"        # Implemented but needs work
    PENDING = "pending"        # Not yet implemented
    BLOCKED = "blocked"        # Blocked by dependencies
    SKIPPED = "skipped"        # Intentionally skipped


class HandoffStatus(BaseModel):
    """
    Status of a single Step's handoff.
    """
    step_name: str = Field(..., description="Step name, e.g. Step 7")
    step_number: int = Field(..., description="Step number")
    status: StepStatus = Field(default=StepStatus.PENDING)
    validated: bool = Field(default=False)
    services_implemented: List[str] = Field(default_factory=list)
    adapters_implemented: List[str] = Field(default_factory=list)
    tests_passing: bool = Field(default=False)
    test_coverage: Optional[float] = Field(None, description="Test coverage %")
    known_issues: List[str] = Field(default_factory=list)
    dependencies: List[int] = Field(default_factory=list, description="Depends on steps")
    notes: str = Field(default="")

    class Config:
        use_enum_values = True


class ProjectHandoff(BaseModel):
    """
    Complete project handoff document.
    """
    generated_at: datetime = Field(default_factory=datetime.utcnow)
    project_name: str = Field(default="CFD-AI Workbench")
    version: str = Field(default="0.1.0")
    steps: List[HandoffStatus] = Field(default_factory=list)
    overall_status: str = Field(default="in_progress")
    ready_for_next_phase: bool = Field(default=False)
    critical_blockers: List[str] = Field(default_factory=list)
    recommendations: List[str] = Field(default_factory=list)
