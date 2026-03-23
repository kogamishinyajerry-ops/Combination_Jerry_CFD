"""Postprocessor Configuration"""

from pydantic import BaseModel, Field
from typing import Dict, Any, List


class MetricExtractionConfig(BaseModel):
    """Configuration for metric extraction"""

    # Default thresholds for metric availability
    unavailable_placeholder: str = Field(
        default="Metric extraction not available",
        description="Placeholder text for unavailable metrics"
    )

    # Extraction settings
    max_log_lines_to_parse: int = Field(
        default=5000,
        description="Maximum log lines to parse for metrics"
    )

    # Plot settings
    plot_dpi: int = Field(default=150, description="DPI for residual plots")
    plot_width_inches: int = Field(default=10, description="Plot width in inches")
    plot_height_inches: float = Field(default=6.0, description="Plot height in inches")
    plot_style: str = Field(default="seaborn-v0_8-whitegrid", description="Matplotlib style")

    # Metric categories to extract
    extract_pressure_drop: bool = Field(default=True)
    extract_velocity_range: bool = Field(default=True)
    extract_forces: bool = Field(default=True)
    extract_flow_rates: bool = Field(default=True)
    extract_continuity: bool = Field(default=True)


class PostprocessorConfig(BaseModel):
    """Main configuration for postprocessor service"""

    metric_extraction: MetricExtractionConfig = Field(
        default_factory=MetricExtractionConfig,
        description="Metric extraction configuration"
    )

    # Artifact store settings
    artifact_base_path: str = Field(
        default="workspace/artifacts",
        description="Base path for artifact storage"
    )

    # Logging
    log_level: str = Field(default="INFO")


# Default configuration
DEFAULT_CONFIG = PostprocessorConfig()
