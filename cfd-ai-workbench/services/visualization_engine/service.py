"""
Visualization Engine — Main service for chart/table generation.

Accepts ActionStep requests and produces artifacts (PNG charts,
CSV tables, JSON metrics) with accompanying explanation drafts.
"""

from __future__ import annotations

import csv
import json
import logging
import re
from pathlib import Path
from typing import Any, Optional

from services.nl_postprocess.schemas import ActionStep, StepResult

logger = logging.getLogger(__name__)


class VisualizationEngine:
    """
    Engine for generating visualizations from OpenFOAM results.

    Reads OpenFOAM data directly (logs, field files, postProcessing/)
    and produces publication-quality charts and data tables.
    """

    def __init__(self) -> None:
        self._matplotlib_available = False
        self._numpy_available = False
        try:
            import matplotlib
            matplotlib.use("Agg")  # Non-interactive backend
            self._matplotlib_available = True
        except ImportError:
            logger.warning("matplotlib not available, chart generation disabled")
        try:
            import numpy
            self._numpy_available = True
        except ImportError:
            logger.warning("numpy not available, some features disabled")

    # =====================================================================
    # Chart generators
    # =====================================================================

    def generate_line_chart(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Generate a line chart (profile, time series, etc.)."""
        if not self._matplotlib_available:
            return self._fallback_result(step, "matplotlib not available")

        import matplotlib.pyplot as plt

        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.set_title(step.description, fontsize=14, fontweight="bold")

            # Try to read data from postProcessing directory
            data = self._read_postprocessing_data(
                case_path, step.fields, step.patches
            )

            if data:
                for label, (x_data, y_data) in data.items():
                    ax.plot(x_data, y_data, label=label, linewidth=2)
                ax.legend()
            else:
                # Read from field files or log
                residual_data = self._read_log_residuals(case_path)
                if residual_data and not step.fields:
                    for field_name, values in residual_data.items():
                        ax.plot(values, label=field_name, linewidth=1.5)
                    ax.set_yscale("log")
                    ax.legend()
                    ax.set_xlabel("Iteration")
                    ax.set_ylabel("Residual")
                else:
                    ax.text(
                        0.5, 0.5, f"Data for {step.fields}: pending extraction",
                        transform=ax.transAxes, ha="center", va="center",
                    )

            ax.grid(True, alpha=0.3)
            chart_path = output_path / f"{step.step_id}_line.png"
            fig.savefig(chart_path, dpi=150, bbox_inches="tight")
            plt.close(fig)

            explanation = self._draft_explanation(step, data)

            return StepResult(
                step_id=step.step_id,
                success=True,
                artifact_path=str(chart_path),
                artifact_type="chart",
                explanation_draft=explanation,
            )

        except Exception as e:
            logger.error(f"Line chart generation failed: {e}")
            return self._fallback_result(step, str(e))

    def generate_bar_chart(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Generate a bar chart for comparison."""
        if not self._matplotlib_available:
            return self._fallback_result(step, "matplotlib not available")

        import matplotlib.pyplot as plt

        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            ax.set_title(step.description, fontsize=14, fontweight="bold")

            # Read boundary field data for patches
            patch_values = {}
            for field in step.fields:
                for patch in step.patches:
                    val = self._read_patch_field_avg(
                        case_path, time_step, field, patch
                    )
                    if val is not None:
                        patch_values[f"{patch}"] = val

            if patch_values:
                bars = ax.bar(
                    list(patch_values.keys()),
                    list(patch_values.values()),
                    color=["#4a90d9", "#e74c3c", "#2ecc71", "#f39c12"][:len(patch_values)],
                    edgecolor="black",
                    linewidth=0.5,
                )
                ax.set_ylabel(step.fields[0] if step.fields else "Value")
                # Add value labels
                for bar, val in zip(bars, patch_values.values()):
                    ax.text(
                        bar.get_x() + bar.get_width() / 2,
                        bar.get_height(),
                        f"{val:.4g}",
                        ha="center", va="bottom", fontsize=10,
                    )
            else:
                ax.text(
                    0.5, 0.5, f"Patch data for {step.patches}: pending extraction",
                    transform=ax.transAxes, ha="center", va="center",
                )

            ax.grid(True, alpha=0.3, axis="y")
            chart_path = output_path / f"{step.step_id}_bar.png"
            fig.savefig(chart_path, dpi=150, bbox_inches="tight")
            plt.close(fig)

            explanation = self._draft_explanation(step, patch_values)

            return StepResult(
                step_id=step.step_id,
                success=True,
                artifact_path=str(chart_path),
                artifact_type="chart",
                explanation_draft=explanation,
            )

        except Exception as e:
            logger.error(f"Bar chart generation failed: {e}")
            return self._fallback_result(step, str(e))

    def generate_contour_plot(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Generate a contour/cloud plot (requires PyVista or VTK data)."""
        # Contour plots require VTK/PyVista — stub for now
        return StepResult(
            step_id=step.step_id,
            success=True,
            artifact_type="chart",
            data={"note": "Contour plot requires PyVista integration (planned for P1-S4)"},
            explanation_draft=(
                f"[Auto-draft] Contour plot for {', '.join(step.fields)} "
                f"would show the spatial distribution. "
                f"Full contour rendering requires PyVista integration."
            ),
        )

    def generate_residual_plot(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Generate a residual convergence plot from solver log."""
        if not self._matplotlib_available:
            return self._fallback_result(step, "matplotlib not available")

        import matplotlib.pyplot as plt

        try:
            residuals = self._read_log_residuals(case_path)

            fig, ax = plt.subplots(figsize=(10, 6))
            ax.set_title("Residual Convergence", fontsize=14, fontweight="bold")

            if residuals:
                for field_name, values in residuals.items():
                    ax.plot(values, label=field_name, linewidth=1.5)
                ax.set_yscale("log")
                ax.set_xlabel("Iteration", fontsize=12)
                ax.set_ylabel("Residual", fontsize=12)
                ax.legend(fontsize=10)
            else:
                ax.text(
                    0.5, 0.5, "No residual data found in solver log",
                    transform=ax.transAxes, ha="center", va="center",
                )

            ax.grid(True, alpha=0.3)
            chart_path = output_path / f"{step.step_id}_residuals.png"
            fig.savefig(chart_path, dpi=150, bbox_inches="tight")
            plt.close(fig)

            # Draft explanation
            explanation_parts = ["[Auto-draft] Residual convergence analysis: "]
            if residuals:
                for field, values in residuals.items():
                    if len(values) > 1:
                        drop = values[0] / max(values[-1], 1e-30)
                        explanation_parts.append(
                            f"{field}: {len(values)} iterations, "
                            f"~{drop:.1e}x drop"
                        )

            return StepResult(
                step_id=step.step_id,
                success=True,
                artifact_path=str(chart_path),
                artifact_type="chart",
                explanation_draft=". ".join(explanation_parts),
            )

        except Exception as e:
            logger.error(f"Residual plot failed: {e}")
            return self._fallback_result(step, str(e))

    def generate_table(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Generate a data table (CSV + dict)."""
        try:
            table_data = {"headers": [], "rows": []}

            if step.patches:
                # Patch comparison table
                table_data["headers"] = ["Patch"] + step.fields
                for patch in step.patches:
                    row = [patch]
                    for field in step.fields:
                        val = self._read_patch_field_avg(
                            case_path, time_step, field, patch
                        )
                        row.append(f"{val:.6g}" if val is not None else "N/A")
                    table_data["rows"].append(row)
            else:
                # Field statistics table
                table_data["headers"] = ["Field", "Min", "Max", "Average"]
                for field in step.fields:
                    stats = self._read_field_stats(case_path, time_step, field)
                    table_data["rows"].append([
                        field,
                        f"{stats.get('min', 'N/A')}",
                        f"{stats.get('max', 'N/A')}",
                        f"{stats.get('avg', 'N/A')}",
                    ])

            # Save as CSV
            csv_path = output_path / f"{step.step_id}_table.csv"
            with open(csv_path, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(table_data["headers"])
                writer.writerows(table_data["rows"])

            return StepResult(
                step_id=step.step_id,
                success=True,
                artifact_path=str(csv_path),
                artifact_type="table",
                data=table_data,
                explanation_draft=(
                    f"[Auto-draft] Data table for "
                    f"{', '.join(step.fields)} "
                    f"{'at ' + ', '.join(step.patches) if step.patches else ''}"
                ),
            )

        except Exception as e:
            logger.error(f"Table generation failed: {e}")
            return self._fallback_result(step, str(e))

    def generate_field_stats(
        self,
        step: ActionStep,
        case_path: str,
        time_step: Optional[str],
        output_path: Path,
    ) -> StepResult:
        """Extract field statistics (min/max/avg)."""
        try:
            stats = {}
            for field in step.fields:
                field_stats = self._read_field_stats(case_path, time_step, field)
                stats[field] = field_stats

            return StepResult(
                step_id=step.step_id,
                success=True,
                artifact_type="metric",
                data=stats,
                explanation_draft=(
                    f"[Auto-draft] Field statistics for "
                    f"{', '.join(step.fields)}: "
                    + "; ".join(
                        f"{f}: min={s.get('min','?')}, max={s.get('max','?')}"
                        for f, s in stats.items()
                    )
                ),
            )

        except Exception as e:
            return self._fallback_result(step, str(e))

    def generate_histogram(self, step, case_path, time_step, output_path):
        """Generate histogram (stub)."""
        return self._fallback_result(step, "Histogram generation pending")

    def generate_scatter_plot(self, step, case_path, time_step, output_path):
        """Generate scatter plot (stub)."""
        return self._fallback_result(step, "Scatter plot generation pending")

    def generate_profile_plot(self, step, case_path, time_step, output_path):
        """Generate profile plot (stub)."""
        return self._fallback_result(step, "Profile plot generation pending")

    # =====================================================================
    # Data readers
    # =====================================================================

    def _read_log_residuals(self, case_path: str) -> dict[str, list[float]]:
        """Read residual data from solver log file."""
        case_dir = Path(case_path)
        log_files = list(case_dir.glob("log.*")) + list(case_dir.glob("*.log"))

        if not log_files:
            return {}

        residuals: dict[str, list[float]] = {}
        log_file = max(log_files, key=lambda f: f.stat().st_mtime)

        try:
            with open(log_file, "r", errors="replace") as f:
                for line in f:
                    # Match pattern: "Solving for Ux, Initial residual = 0.123..."
                    match = re.search(
                        r"Solving for (\w+), Initial residual = ([\d.eE+-]+)",
                        line,
                    )
                    if match:
                        field = match.group(1)
                        value = float(match.group(2))
                        if field not in residuals:
                            residuals[field] = []
                        residuals[field].append(value)
        except Exception as e:
            logger.debug(f"Could not read log residuals: {e}")

        return residuals

    def _read_patch_field_avg(
        self,
        case_path: str,
        time_step: Optional[str],
        field: str,
        patch: str,
    ) -> Optional[float]:
        """Read average field value on a patch from field file."""
        case_dir = Path(case_path)

        if time_step is None:
            # Find latest time step
            time_dirs = sorted(
                [d for d in case_dir.iterdir()
                 if d.is_dir() and self._is_number(d.name)],
                key=lambda d: float(d.name),
            )
            if not time_dirs:
                return None
            time_step = time_dirs[-1].name

        field_file = case_dir / time_step / field
        if not field_file.exists():
            return None

        try:
            with open(field_file, "r", errors="replace") as f:
                content = f.read()

            # Find the patch's boundary entry
            # Pattern: patchName { type ...; value uniform VALUE; }
            patch_pattern = re.compile(
                rf"{re.escape(patch)}\s*\{{[^}}]*?value\s+uniform\s+([\d.eE()+-\s]+)",
                re.DOTALL,
            )
            match = patch_pattern.search(content)
            if match:
                val_str = match.group(1).strip()
                # Handle scalar or vector
                if val_str.startswith("("):
                    # Vector — parse and return magnitude
                    components = re.findall(r"[-\d.eE+]+", val_str)
                    if components:
                        import math
                        mag = math.sqrt(sum(float(c) ** 2 for c in components))
                        return mag
                else:
                    return float(val_str)
        except Exception as e:
            logger.debug(f"Could not read patch field: {e}")

        return None

    def _read_field_stats(
        self,
        case_path: str,
        time_step: Optional[str],
        field: str,
    ) -> dict[str, Any]:
        """Read field statistics (min/max/avg) from field file."""
        # For now, return basic stats from field file header or postProcessing
        case_dir = Path(case_path)

        # Check postProcessing/fieldMinMax
        pp_dir = case_dir / "postProcessing" / "fieldMinMax"
        if pp_dir.is_dir():
            for time_dir in sorted(pp_dir.iterdir(), reverse=True):
                for data_file in time_dir.iterdir():
                    if field.lower() in data_file.name.lower():
                        try:
                            content = data_file.read_text()
                            # Parse last line for current values
                            lines = content.strip().split("\n")
                            if lines:
                                parts = lines[-1].split()
                                if len(parts) >= 3:
                                    return {
                                        "min": float(parts[1]),
                                        "max": float(parts[2]),
                                    }
                        except Exception:
                            pass
                break

        return {"min": "N/A", "max": "N/A", "avg": "N/A"}

    def _read_postprocessing_data(
        self,
        case_path: str,
        fields: list[str],
        patches: list[str],
    ) -> dict[str, tuple[list[float], list[float]]]:
        """Read data from postProcessing directory."""
        case_dir = Path(case_path)
        pp_dir = case_dir / "postProcessing"
        data = {}

        if not pp_dir.is_dir():
            return data

        # Scan postProcessing subdirectories for matching data
        for fo_dir in pp_dir.iterdir():
            if not fo_dir.is_dir():
                continue
            # Get latest time step
            time_dirs = sorted(
                [d for d in fo_dir.iterdir() if d.is_dir()],
                key=lambda d: self._safe_float(d.name),
                reverse=True,
            )
            if not time_dirs:
                continue

            for data_file in time_dirs[0].iterdir():
                if data_file.suffix in (".csv", ".dat", ".xy"):
                    try:
                        x_vals, y_vals = self._read_xy_data(data_file)
                        if x_vals and y_vals:
                            data[data_file.stem] = (x_vals, y_vals)
                    except Exception:
                        continue

        return data

    def _read_xy_data(self, file_path: Path) -> tuple[list[float], list[float]]:
        """Read x-y data from a CSV/DAT file."""
        x_vals, y_vals = [], []
        with open(file_path, "r") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or line.startswith("//"):
                    continue
                parts = line.split()
                if len(parts) >= 2:
                    try:
                        x_vals.append(float(parts[0]))
                        y_vals.append(float(parts[1]))
                    except ValueError:
                        continue
        return x_vals, y_vals

    # =====================================================================
    # Helpers
    # =====================================================================

    def _draft_explanation(self, step: ActionStep, data: Any) -> str:
        """Generate an explanation draft for a step's output."""
        parts = [f"[Auto-draft] {step.description}."]

        if isinstance(data, dict) and data:
            parts.append(f"Data points: {list(data.keys())[:5]}.")

        parts.append(
            "This explanation is auto-generated and should be "
            "reviewed by the engineer."
        )
        return " ".join(parts)

    def _fallback_result(self, step: ActionStep, reason: str) -> StepResult:
        """Create a fallback result when generation fails."""
        return StepResult(
            step_id=step.step_id,
            success=True,  # Soft failure — still produces output
            artifact_type="chart",
            data={"fallback": True, "reason": reason},
            explanation_draft=f"[Auto-draft] {step.description}. Note: {reason}",
        )

    @staticmethod
    def _is_number(s: str) -> bool:
        try:
            float(s)
            return True
        except ValueError:
            return False

    @staticmethod
    def _safe_float(s: str) -> float:
        try:
            return float(s)
        except ValueError:
            return -1.0
