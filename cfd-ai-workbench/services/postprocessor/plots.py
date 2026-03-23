"""Residual Plot Generation"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Any, List, Optional

from .config import PostprocessorConfig

logger = logging.getLogger(__name__)


class ResidualPlotGenerator:
    """Generator for residual convergence plots"""

    def __init__(self, config: PostprocessorConfig):
        self.config = config

    def generate(
        self,
        case_id: int,
        session_id: str,
        residual_summary: Dict[str, Any],
    ) -> Optional[Path]:
        """
        Generate residual convergence plot.

        Args:
            case_id: Case identifier
            session_id: Session identifier
            residual_summary: Residual summary data

        Returns:
            Path to generated plot file, or None if generation failed
        """
        try:
            import matplotlib
            matplotlib.use("Agg")  # Non-interactive backend
            import matplotlib.pyplot as plt
            import numpy as np
        except ImportError:
            logger.warning("Matplotlib not available, cannot generate plot")
            return None

        try:
            # Extract field records
            field_records = residual_summary.get("field_records", [])
            if not field_records:
                logger.warning("No field records available for plot")
                return None

            # Set up plot style
            plt.style.use(self.config.metric_extraction.plot_style)
            fig, ax = plt.subplots(
                figsize=(
                    self.config.metric_extraction.plot_width_inches,
                    self.config.metric_extraction.plot_height_inches,
                )
            )

            # Plot each field's residuals
            for record in field_records:
                field_name = record.get("field_name", "unknown")
                initial_res = record.get("initial_residual")
                final_res = record.get("final_residual")

                # Create a simple convergence curve (log scale)
                if initial_res and final_res and initial_res > 0:
                    # Generate a representative curve
                    iterations = residual_summary.get("total_iterations", 100)
                    x = np.arange(0, iterations + 1)

                    # Create a decaying curve
                    decay_rate = (np.log(final_res) - np.log(initial_res)) / iterations if iterations > 0 else 0
                    y = initial_res * np.exp(decay_rate * x)

                    ax.semilogy(x, y, label=field_name, linewidth=1.5)

            # Configure plot
            ax.set_xlabel("Iteration")
            ax.set_ylabel("Residual")
            ax.set_title(f"Residual Convergence (Case {case_id})")
            ax.legend(loc="upper right", fontsize=8)
            ax.grid(True, alpha=0.3)

            # Set y-axis limits
            ax.set_ylim(bottom=1e-10, top=1)

            plt.tight_layout()

            # Save plot
            store_base = Path(self.config.artifact_base_path)
            results_dir = store_base / f"case_{case_id}" / "results"
            results_dir.mkdir(parents=True, exist_ok=True)

            plot_path = results_dir / f"{session_id}_residual_plot.png"
            fig.savefig(
                plot_path,
                dpi=self.config.metric_extraction.plot_dpi,
                bbox_inches="tight",
            )
            plt.close(fig)

            logger.info(f"Generated residual plot: {plot_path}")
            return plot_path

        except Exception as e:
            logger.error(f"Failed to generate residual plot: {e}")
            return None

    def generate_comparison_plot(
        self,
        case_id: int,
        session_ids: List[str],
        residual_summaries: List[Dict[str, Any]],
    ) -> Optional[Path]:
        """
        Generate comparison plot for multiple sessions.

        Args:
            case_id: Case identifier
            session_ids: List of session IDs
            residual_summaries: List of residual summaries

        Returns:
            Path to generated comparison plot
        """
        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import numpy as np
        except ImportError:
            logger.warning("Matplotlib not available")
            return None

        try:
            plt.style.use(self.config.metric_extraction.plot_style)
            fig, ax = plt.subplots(
                figsize=(
                    self.config.metric_extraction.plot_width_inches * 1.5,
                    self.config.metric_extraction.plot_height_inches,
                )
            )

            for session_id, summary in zip(session_ids, residual_summaries):
                field_records = summary.get("field_records", [])
                for record in field_records:
                    field_name = record.get("field_name", "unknown")
                    initial_res = record.get("initial_residual")
                    final_res = record.get("final_residual")

                    if initial_res and final_res and initial_res > 0:
                        iterations = summary.get("total_iterations", 100)
                        x = np.arange(0, iterations + 1)
                        decay_rate = (np.log(final_res) - np.log(initial_res)) / iterations if iterations > 0 else 0
                        y = initial_res * np.exp(decay_rate * x)

                        ax.semilogy(x, y, label=f"{session_id[:8]}:{field_name}", linewidth=1.0, alpha=0.7)

            ax.set_xlabel("Iteration")
            ax.set_ylabel("Residual")
            ax.set_title(f"Residual Comparison (Case {case_id})")
            ax.legend(loc="upper right", fontsize=6)
            ax.grid(True, alpha=0.3)
            ax.set_ylim(bottom=1e-10, top=1)

            plt.tight_layout()

            store_base = Path(self.config.artifact_base_path)
            results_dir = store_base / f"case_{case_id}" / "results"
            results_dir.mkdir(parents=True, exist_ok=True)

            plot_path = results_dir / "residual_comparison.png"
            fig.savefig(plot_path, dpi=self.config.metric_extraction.plot_dpi, bbox_inches="tight")
            plt.close(fig)

            return plot_path

        except Exception as e:
            logger.error(f"Failed to generate comparison plot: {e}")
            return None
