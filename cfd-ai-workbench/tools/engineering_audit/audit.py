"""
Engineering Auditor - Main audit logic.

This module implements the core audit functionality:
- Code structure analysis
- Architecture compliance checking
- Tech debt identification
- Cleanup action generation
"""

from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import List, Dict, Optional, Set, Any
from datetime import datetime

from .schemas import (
    TechDebtPriority,
    TechDebtStatus,
    TechDebtItem,
    TechDebtRegister,
    AuditFinding,
    FindingCategory,
    EngineeringAuditReport,
    CleanupAction,
    CleanupActionsReport,
)


class EngineeringAuditor:
    """
    Main engineering auditor class.

    Performs comprehensive audit of:
    - Service layer architecture compliance
    - Adapter consumption
    - Code quality patterns
    - Test coverage
    - Documentation completeness
    """

    def __init__(self, project_root: Path):
        """
        Initialize the auditor.

        Args:
            project_root: Root directory of the project
        """
        self.project_root = Path(project_root)
        self.services_dir = self.project_root / "services"
        self.adapters_dir = self.project_root / "adapters"
        self.core_dir = self.project_root / "core"
        self.tests_dir = self.project_root / "tests"
        self.docs_dir = self.project_root / "docs"

        self._findings: List[AuditFinding] = []
        self._tech_debts: List[TechDebtItem] = []
        self._cleanup_actions: List[CleanupAction] = []

    def run_full_audit(self) -> EngineeringAuditReport:
        """
        Run a complete engineering audit.

        Returns:
            EngineeringAuditReport with all findings
        """
        print("Starting engineering audit...")

        # Run all audit checks
        self._audit_service_layer()
        self._audit_adapter_consumption()
        self._audit_code_quality()
        self._audit_testing()
        self._audit_documentation()
        self._audit_configuration()

        # Generate summary
        summary = self._generate_summary()

        # Get blocking items
        blocking = [f.finding_id for f in self._findings if f.severity == TechDebtPriority.P0]

        return EngineeringAuditReport(
            generated_at=datetime.utcnow(),
            version="1.0.0",
            modules_audited=[
                "services/",
                "adapters/",
                "core/",
                "tests/",
                "docs/",
                "configs/",
            ],
            findings=self._findings,
            summary=summary,
            blocking_items=blocking,
            tech_debt_count=len(self._tech_debts),
        )

    def generate_tech_debt_register(self) -> TechDebtRegister:
        """
        Generate tech debt register from findings.

        Returns:
            TechDebtRegister with all tech debt items
        """
        # Convert P0/P1 findings to tech debt items
        for finding in self._findings:
            if finding.severity in [TechDebtPriority.P0, TechDebtPriority.P1]:
                item = TechDebtItem(
                    item_id=f"TD-{finding.finding_id}",
                    title=finding.description[:80],
                    priority=finding.severity,
                    module=finding.location,
                    description=finding.description,
                    impact=f"Impacts {finding.category}",
                    recommended_fix=finding.recommendation,
                    status=TechDebtStatus.OPEN,
                )
                self._tech_debts.append(item)

        return TechDebtRegister(
            generated_at=datetime.utcnow(),
            items=self._tech_debts,
        )

    def generate_cleanup_actions(self) -> CleanupActionsReport:
        """
        Generate cleanup actions from findings.

        Returns:
            CleanupActionsReport with actionable items
        """
        action_counter = 1

        for finding in self._findings:
            if finding.severity in [TechDebtPriority.P0, TechDebtPriority.P1]:
                action = CleanupAction(
                    action_id=f"CA-{action_counter:03d}",
                    finding_id=finding.finding_id,
                    title=f"Fix: {finding.description[:50]}",
                    description=finding.recommendation,
                    file_path=finding.location,
                    automated=False,
                    status="pending",
                )
                self._cleanup_actions.append(action)
                action_counter += 1

        return CleanupActionsReport(
            generated_at=datetime.utcnow(),
            actions=self._cleanup_actions,
        )

    # -------------------------------------------------------------------------
    # Service Layer Audit
    # -------------------------------------------------------------------------

    def _audit_service_layer(self) -> None:
        """Audit service layer for architecture compliance."""
        print("  Auditing service layer...")

        if not self.services_dir.exists():
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P0,
                location="services/",
                description="Services directory not found",
                recommendation="Create services/ directory with service modules",
            )
            return

        # Check each service module
        service_modules = list(self.services_dir.iterdir())

        for module in service_modules:
            if module.is_dir() and not module.name.startswith("_"):
                self._audit_service_module(module)

    def _audit_service_module(self, module_path: Path) -> None:
        """Audit a single service module."""
        module_name = module_path.name

        # Check for service.py
        service_file = module_path / "service.py"
        if not service_file.exists():
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P2,
                location=f"services/{module_name}/",
                description=f"Missing service.py in {module_name}",
                recommendation=f"Create services/{module_name}/service.py with main service class",
            )
            return

        # Parse the service file
        try:
            content = service_file.read_text(encoding="utf-8")
            self._analyze_service_file(service_file, content, module_name)
        except Exception as e:
            self._add_finding(
                category=FindingCategory.CODE_QUALITY,
                severity=TechDebtPriority.P2,
                location=str(service_file),
                description=f"Cannot parse service file: {e}",
                recommendation="Fix syntax errors in service file",
            )

    def _analyze_service_file(self, file_path: Path, content: str, module_name: str) -> None:
        """Analyze a service file for patterns."""
        # Check for direct subprocess usage (should use adapters)
        if "subprocess.run" in content or "subprocess.Popen" in content:
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P1,
                location=str(file_path),
                description=f"{module_name}: Direct subprocess usage bypasses adapters",
                recommendation="Use adapters/openfoam/process_utils.py instead of direct subprocess",
            )

        # Check for direct database access in services
        if "Session" in content and "sqlalchemy" in content.lower():
            # This is OK for persistence, but check if it's doing direct queries
            pass  # Allow for now

        # Check for hardcoded paths
        hardcoded_path_pattern = r'["\'](?:/[\w/]+|[A-Z]:\\[\w\\]+)["\']'
        matches = re.findall(hardcoded_path_pattern, content)
        if matches:
            # Filter out common acceptable patterns
            real_hardcoded = [m for m in matches if not any(
                skip in m for skip in ["/tmp", "/dev/null", "constant", "system", "0/"]
            )]
            if real_hardcoded:
                self._add_finding(
                    category=FindingCategory.CODE_QUALITY,
                    severity=TechDebtPriority.P2,
                    location=str(file_path),
                    description=f"{module_name}: Hardcoded paths detected",
                    recommendation="Move paths to configuration",
                )

        # Check for proper event emission
        if "CaseEvent" not in content and "EventType" not in content:
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P1,
                location=str(file_path),
                description=f"{module_name}: No event emission for audit trail",
                recommendation="Add CaseEvent creation for state transitions",
            )

        # Check for Artifact database recording
        if "Artifact" not in content and "artifact_type" not in content.lower():
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P1,
                location=str(file_path),
                description=f"{module_name}: No Artifact database recording",
                recommendation="Create Artifact records when saving files",
            )

    # -------------------------------------------------------------------------
    # Adapter Consumption Audit
    # -------------------------------------------------------------------------

    def _audit_adapter_consumption(self) -> None:
        """Audit adapter layer for proper consumption."""
        print("  Auditing adapter consumption...")

        if not self.adapters_dir.exists():
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P0,
                location="adapters/",
                description="Adapters directory not found",
                recommendation="Create adapters/ directory for external tool interfaces",
            )
            return

        # Find all adapters
        adapters = self._find_adapters()

        # Check if services import and use adapters
        for adapter_name, adapter_path in adapters.items():
            self._check_adapter_usage(adapter_name, adapter_path)

    def _find_adapters(self) -> Dict[str, Path]:
        """Find all adapter modules."""
        adapters = {}

        for adapter_dir in self.adapters_dir.iterdir():
            if adapter_dir.is_dir() and not adapter_dir.name.startswith("_"):
                adapters[adapter_dir.name] = adapter_dir

        return adapters

    def _check_adapter_usage(self, adapter_name: str, adapter_path: Path) -> None:
        """Check if an adapter is being used by services."""
        # Get the main module file
        main_files = list(adapter_path.glob("*.py"))
        if not main_files:
            return

        # Collect exported names
        exported_names = set()
        for f in main_files:
            try:
                content = f.read_text(encoding="utf-8")
                # Find class and function definitions
                classes = re.findall(r'class\s+(\w+)', content)
                functions = re.findall(r'def\s+(\w+)', content)
                exported_names.update(classes)
                exported_names.update(functions)
            except:
                pass

        # Check if any service imports from this adapter
        usage_found = False
        for service_dir in self.services_dir.iterdir():
            if service_dir.is_dir():
                for py_file in service_dir.rglob("*.py"):
                    try:
                        content = py_file.read_text(encoding="utf-8")
                        if f"from adapters.{adapter_name}" in content or f"adapters.{adapter_name}" in content:
                            usage_found = True
                            break
                    except:
                        pass
                if usage_found:
                    break

        if not usage_found and exported_names:
            self._add_finding(
                category=FindingCategory.ARCHITECTURE,
                severity=TechDebtPriority.P2,
                location=f"adapters/{adapter_name}/",
                description=f"Adapter {adapter_name} not consumed by any service",
                recommendation=f"Use {adapter_name} adapter in relevant services or remove if unused",
            )

    # -------------------------------------------------------------------------
    # Code Quality Audit
    # -------------------------------------------------------------------------

    def _audit_code_quality(self) -> None:
        """Audit code quality patterns."""
        print("  Auditing code quality...")

        # Check for duplicate code patterns
        self._check_duplicate_patterns()

        # Check for exception handling
        self._check_exception_handling()

        # Check for type hints
        self._check_type_hints()

    def _check_duplicate_patterns(self) -> None:
        """Check for common duplicate patterns."""
        # Common patterns that might be duplicated
        patterns_to_check = [
            (r'json\.dumps', "JSON serialization"),
            (r'Path\([^)]+\)\.mkdir', "Directory creation"),
            (r'\.read_text\(', "File reading"),
            (r'\.write_text\(', "File writing"),
            (r're\.compile', "Regex compilation"),
        ]

        pattern_locations: Dict[str, List[str]] = {}

        for py_file in self.project_root.rglob("*.py"):
            if ".venv" in str(py_file) or "__pycache__" in str(py_file):
                continue

            try:
                content = py_file.read_text(encoding="utf-8")
                for pattern, name in patterns_to_check:
                    if re.search(pattern, content):
                        rel_path = str(py_file.relative_to(self.project_root))
                        if name not in pattern_locations:
                            pattern_locations[name] = []
                        pattern_locations[name].append(rel_path)
            except:
                pass

        # Flag patterns used in many places (potential for consolidation)
        for name, locations in pattern_locations.items():
            if len(locations) > 5:
                self._add_finding(
                    category=FindingCategory.CODE_QUALITY,
                    severity=TechDebtPriority.P3,
                    location="multiple files",
                    description=f"{name} used in {len(locations)} places - consider consolidation",
                    recommendation=f"Create shared utility for {name}",
                    evidence=f"Found in: {', '.join(locations[:3])}...",
                )

    def _check_exception_handling(self) -> None:
        """Check for poor exception handling patterns."""
        for py_file in self.project_root.rglob("*.py"):
            if ".venv" in str(py_file) or "__pycache__" in str(py_file):
                continue

            try:
                content = py_file.read_text(encoding="utf-8")

                # Check for bare except
                if re.search(r'except\s*:', content):
                    rel_path = str(py_file.relative_to(self.project_root))
                    self._add_finding(
                        category=FindingCategory.CODE_QUALITY,
                        severity=TechDebtPriority.P1,
                        location=rel_path,
                        description="Bare 'except:' clause catches all exceptions",
                        recommendation="Catch specific exceptions or use 'except Exception as e:'",
                    )

                # Check for pass in except
                if re.search(r'except.*:\s*pass', content):
                    rel_path = str(py_file.relative_to(self.project_root))
                    self._add_finding(
                        category=FindingCategory.CODE_QUALITY,
                        severity=TechDebtPriority.P1,
                        location=rel_path,
                        description="Exception silently swallowed with 'pass'",
                        recommendation="Log the exception or handle it properly",
                    )

            except:
                pass

    def _check_type_hints(self) -> None:
        """Check for missing type hints in key files."""
        # Only check service files for type hints
        for service_file in self.services_dir.rglob("service.py"):
            try:
                content = service_file.read_text(encoding="utf-8")

                # Check if file has type hints
                has_type_hints = "-> " in content or ": " in content

                if not has_type_hints:
                    self._add_finding(
                        category=FindingCategory.CODE_QUALITY,
                        severity=TechDebtPriority.P3,
                        location=str(service_file.relative_to(self.project_root)),
                        description="Service file lacks type hints",
                        recommendation="Add type hints for better IDE support and type checking",
                    )
            except:
                pass

    # -------------------------------------------------------------------------
    # Testing Audit
    # -------------------------------------------------------------------------

    def _audit_testing(self) -> None:
        """Audit test coverage and quality."""
        print("  Auditing testing...")

        if not self.tests_dir.exists():
            self._add_finding(
                category=FindingCategory.TESTING,
                severity=TechDebtPriority.P0,
                location="tests/",
                description="Tests directory not found",
                recommendation="Create tests/ directory with test files",
            )
            return

        # Check for fixture directory
        fixtures_dir = self.tests_dir / "fixtures"
        if not fixtures_dir.exists():
            self._add_finding(
                category=FindingCategory.TESTING,
                severity=TechDebtPriority.P1,
                location="tests/fixtures/",
                description="Fixtures directory not found",
                recommendation="Create tests/fixtures/ with test data files",
            )

        # Check test file coverage
        service_count = len(list(self.services_dir.glob("*/service.py")))
        test_count = len(list(self.tests_dir.rglob("test_*.py")))

        if service_count > 0 and test_count < service_count:
            self._add_finding(
                category=FindingCategory.TESTING,
                severity=TechDebtPriority.P1,
                location="tests/",
                description=f"Test coverage gap: {service_count} services, {test_count} test files",
                recommendation="Add tests for each service module",
            )

        # Check for integration tests
        integration_dir = self.tests_dir / "integration"
        if not integration_dir.exists():
            self._add_finding(
                category=FindingCategory.TESTING,
                severity=TechDebtPriority.P2,
                location="tests/integration/",
                description="No integration tests directory",
                recommendation="Create tests/integration/ for integration tests",
            )

        # Check for smoke tests
        smoke_dir = self.tests_dir / "smoke"
        smoke_files = list(self.tests_dir.glob("*smoke*.py"))

        if not smoke_dir.exists() and not smoke_files:
            self._add_finding(
                category=FindingCategory.TESTING,
                severity=TechDebtPriority.P2,
                location="tests/smoke/",
                description="No smoke tests found",
                recommendation="Create tests/smoke/ for quick validation tests",
            )

    # -------------------------------------------------------------------------
    # Documentation Audit
    # -------------------------------------------------------------------------

    def _audit_documentation(self) -> None:
        """Audit documentation completeness."""
        print("  Auditing documentation...")

        required_docs = [
            ("architecture.md", "Architecture documentation"),
            ("workflow.md", "Workflow documentation"),
            ("error_taxonomy.md", "Error taxonomy"),
            ("runtime_validation.md", "Runtime validation guide"),
        ]

        if not self.docs_dir.exists():
            self._add_finding(
                category=FindingCategory.DOCUMENTATION,
                severity=TechDebtPriority.P1,
                location="docs/",
                description="Documentation directory not found",
                recommendation="Create docs/ directory with documentation",
            )
            return

        for doc_name, doc_desc in required_docs:
            doc_path = self.docs_dir / doc_name
            if not doc_path.exists():
                self._add_finding(
                    category=FindingCategory.DOCUMENTATION,
                    severity=TechDebtPriority.P2,
                    location=f"docs/{doc_name}",
                    description=f"Missing {doc_desc}",
                    recommendation=f"Create docs/{doc_name}",
                )

        # Check handoff directory
        handoff_dir = self.docs_dir / "handoff"
        if not handoff_dir.exists():
            self._add_finding(
                category=FindingCategory.DOCUMENTATION,
                severity=TechDebtPriority.P1,
                location="docs/handoff/",
                description="Handoff documentation directory not found",
                recommendation="Create docs/handoff/ with STEP_STATUS.md, KNOWN_LIMITATIONS.md",
            )

    # -------------------------------------------------------------------------
    # Configuration Audit
    # -------------------------------------------------------------------------

    def _audit_configuration(self) -> None:
        """Audit configuration management."""
        print("  Auditing configuration...")

        configs_dir = self.project_root / "configs"

        if not configs_dir.exists():
            self._add_finding(
                category=FindingCategory.CONFIGURATION,
                severity=TechDebtPriority.P1,
                location="configs/",
                description="Configs directory not found",
                recommendation="Create configs/ with settings.py",
            )
            return

        # Check for .env.example
        env_example = self.project_root / ".env.example"
        if not env_example.exists():
            self._add_finding(
                category=FindingCategory.CONFIGURATION,
                severity=TechDebtPriority.P2,
                location=".env.example",
                description="Missing .env.example file",
                recommendation="Create .env.example with documented environment variables",
            )

        # Check for pyproject.toml or requirements.txt
        has_deps = (
            (self.project_root / "pyproject.toml").exists() or
            (self.project_root / "requirements.txt").exists()
        )

        if not has_deps:
            self._add_finding(
                category=FindingCategory.CONFIGURATION,
                severity=TechDebtPriority.P1,
                location="dependencies",
                description="No dependency file found",
                recommendation="Create pyproject.toml or requirements.txt",
            )

    # -------------------------------------------------------------------------
    # Helper Methods
    # -------------------------------------------------------------------------

    def _add_finding(
        self,
        category: FindingCategory,
        severity: TechDebtPriority,
        location: str,
        description: str,
        recommendation: str,
        evidence: Optional[str] = None,
    ) -> None:
        """Add a finding to the audit results."""
        finding_id = f"F-{len(self._findings) + 1:03d}"

        finding = AuditFinding(
            finding_id=finding_id,
            category=category.value,
            severity=severity,
            location=location,
            description=description,
            evidence=evidence,
            recommendation=recommendation,
        )

        self._findings.append(finding)

    def _generate_summary(self) -> Dict[str, int]:
        """Generate summary statistics."""
        summary = {p.value: 0 for p in TechDebtPriority}

        for finding in self._findings:
            # severity is already a string (value from enum)
            severity_val = finding.severity if isinstance(finding.severity, str) else finding.severity.value
            summary[severity_val] += 1

        return summary

    def save_reports(
        self,
        output_dir: Path,
        include_tech_debt: bool = True,
        include_cleanup: bool = True,
    ) -> Dict[str, Path]:
        """
        Save all audit reports to files.

        Args:
            output_dir: Directory to save reports
            include_tech_debt: Whether to save tech debt register
            include_cleanup: Whether to save cleanup actions

        Returns:
            Dict mapping report names to file paths
        """
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        saved_files = {}

        # Save main audit report
        audit_report = self.run_full_audit()
        audit_path = output_dir / "engineering_audit_report.json"
        audit_path.write_text(audit_report.model_dump_json(indent=2), encoding="utf-8")
        saved_files["audit_report"] = audit_path
        print(f"  Saved: {audit_path}")

        # Save tech debt register
        if include_tech_debt:
            tech_debt = self.generate_tech_debt_register()
            tech_debt_path = output_dir / "tech_debt_register.json"
            tech_debt_path.write_text(tech_debt.model_dump_json(indent=2), encoding="utf-8")
            saved_files["tech_debt_register"] = tech_debt_path
            print(f"  Saved: {tech_debt_path}")

        # Save cleanup actions
        if include_cleanup:
            cleanup = self.generate_cleanup_actions()
            cleanup_path = output_dir / "cleanup_actions.json"
            cleanup_path.write_text(cleanup.model_dump_json(indent=2), encoding="utf-8")
            saved_files["cleanup_actions"] = cleanup_path
            print(f"  Saved: {cleanup_path}")

        return saved_files


def run_audit(project_root: Path, output_dir: Optional[Path] = None) -> EngineeringAuditReport:
    """
    Convenience function to run an audit.

    Args:
        project_root: Root directory of the project
        output_dir: Optional directory to save reports

    Returns:
        EngineeringAuditReport
    """
    auditor = EngineeringAuditor(project_root)
    report = auditor.run_full_audit()

    if output_dir:
        auditor.save_reports(output_dir)

    return report
