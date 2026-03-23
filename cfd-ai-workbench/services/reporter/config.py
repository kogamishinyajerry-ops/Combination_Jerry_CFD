"""Reporter Configuration"""

from pydantic import BaseModel, Field
from typing import Dict, List, Optional


class TemplateConfig(BaseModel):
    """Configuration for report templates"""
    template_dir: str = Field(
        default="services/reporter/templates",
        description="Directory containing report templates"
    )

    # Template files
    case_report_md_template: str = Field(
        default="case_report.md.j2",
        description="Template for case report markdown"
    )
    case_report_html_template: str = Field(
        default="case_report.html.j2",
        description="Template for case report HTML"
    )
    executive_summary_template: str = Field(
        default="executive_summary.md.j2",
        description="Template for executive summary"
    )


class ReportContentConfig(BaseModel):
    """Configuration for report content"""
    # Company/project info
    company_name: str = Field(
        default="CFD-AI Workbench",
        description="Company or tool name for reports"
    )
    report_title_prefix: str = Field(
        default="CFD Analysis Report",
        description="Prefix for report titles"
    )

    # Section ordering
    section_order: List[str] = Field(
        default=[
            "case_info",
            "cad_quality",
            "geometry_healing",
            "domain_building",
            "mesh_generation",
            "case_generation",
            "run_execution",
            "review_retry",
            "results",
            "sanity_check",
            "conclusions",
            "recommendations",
        ],
        description="Order of sections in report"
    )

    # Required sections (block report generation if missing)
    required_sections: List[str] = Field(
        default=["case_info", "run_execution"],
        description="Sections that must be present for valid report"
    )

    # Optional sections
    optional_sections: List[str] = Field(
        default=[
            "cad_quality",
            "geometry_healing",
            "domain_building",
            "mesh_generation",
            "case_generation",
            "review_retry",
            "results",
            "sanity_check",
        ],
        description="Sections that are optional"
    )


class ReportExportConfig(BaseModel):
    """Configuration for report export"""
    # Markdown settings
    markdown_extension: str = Field(default=".md")

    # HTML settings
    html_extension: str = Field(default=".html")
    embed_css: bool = Field(
        default=True,
        description="Whether to embed CSS in HTML output"
    )
    html_template: str = Field(
        default="minimal",
        description="HTML template style"
    )

    # PDF settings (future)
    enable_pdf_export: bool = Field(
        default=False,
        description="Whether to enable PDF export (requires additional dependencies)"
    )


class ReporterConfig(BaseModel):
    """Main configuration for reporter service"""

    templates: TemplateConfig = Field(
        default_factory=TemplateConfig
    )
    content: ReportContentConfig = Field(
        default_factory=ReportContentConfig
    )
    export: ReportExportConfig = Field(
        default_factory=ReportExportConfig
    )

    # Artifact store settings
    artifact_base_path: str = Field(
        default="workspace/artifacts",
        description="Base path for artifact storage"
    )

    # Logging
    log_level: str = Field(default="INFO")


# Default configuration
DEFAULT_CONFIG = ReporterConfig()
