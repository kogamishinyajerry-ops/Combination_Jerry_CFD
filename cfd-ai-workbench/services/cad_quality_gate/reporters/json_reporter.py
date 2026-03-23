"""
JSON reporter for CAD quality reports.

Generates human-readable JSON reports from quality check results.
"""

import json
from typing import Any
from pathlib import Path

from ..schemas import QualityReport


class JSONReporter:
    """
    Generate JSON format quality reports.

    The JSON report is designed to be:
    - Machine-readable for downstream processing
    - Human-readable for debugging
    - Compatible with JSON schema validation
    """

    @staticmethod
    def generate(report: QualityReport, pretty: bool = True) -> str:
        """
        Generate JSON report.

        Args:
            report: Quality report to serialize
            pretty: Whether to format with indentation

        Returns:
            JSON string
        """
        if pretty:
            return report.model_dump_json(indent=2)
        return report.model_dump_json()

    @staticmethod
    def save(report: QualityReport, path: Path) -> None:
        """
        Save report to file.

        Args:
            report: Quality report to save
            path: Output file path
        """
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(JSONReporter.generate(report))

    @staticmethod
    def generate_json(payload: Any, pretty: bool = True) -> str:
        """Serialize a generic JSON payload with deterministic formatting."""
        indent = 2 if pretty else None
        return json.dumps(payload, indent=indent, ensure_ascii=False, default=str)

    @staticmethod
    def generate_summary_text(report: QualityReport) -> str:
        """
        Generate a human-readable summary text.

        Args:
            report: Quality report

        Returns:
            Summary text string
        """
        lines = [
            "=" * 60,
            "CAD QUALITY REPORT",
            "=" * 60,
            f"Case ID: {report.case_id}",
            f"Input File: {report.input_file_name}",
            f"Analyzed: {report.analyzed_at.strftime('%Y-%m-%d %H:%M:%S')}",
            "",
            "-" * 60,
            "SUMMARY",
            "-" * 60,
            f"Total Issues: {report.summary.total_issues}",
            f"  Info: {report.summary.info_count}",
            f"  Warning: {report.summary.warning_count}",
            f"  Error: {report.summary.error_count}",
            f"  Fatal: {report.summary.fatal_count}",
            "",
            f"Ready for Fluid Domain: {report.summary.readiness}",
            f"Gate Passed: {report.gate_passed}",
            "",
        ]

        if report.summary.blocking_reasons:
            lines.extend([
                "Blocking Reasons:",
            ])
            for reason in report.summary.blocking_reasons:
                lines.append(f"  - {reason}")
            lines.append("")

        if report.summary.geometry_stats:
            lines.extend([
                "-" * 60,
                "GEOMETRY STATISTICS",
                "-" * 60,
            ])
            for key, value in report.summary.geometry_stats.items():
                lines.append(f"{key}: {value}")
            lines.append("")

        if report.issues:
            lines.extend([
                "-" * 60,
                "ISSUES",
                "-" * 60,
            ])
            for issue in report.issues[:20]:  # Limit to first 20
                lines.extend([
                    f"[{issue.severity.value.upper()}] {issue.issue_type.value}",
                    f"  Message: {issue.message}",
                ])
                if issue.recommendation:
                    lines.append(f"  Recommendation: {issue.recommendation}")
                lines.append("")

            if len(report.issues) > 20:
                lines.append(f"... and {len(report.issues) - 20} more issues")
                lines.append("")

        lines.extend([
            "=" * 60,
        ])

        return "\n".join(lines)

    @staticmethod
    def to_dict(report: QualityReport) -> dict[str, Any]:
        """
        Convert report to dictionary.

        Args:
            report: Quality report

        Returns:
            Dictionary representation
        """
        return report.model_dump()
