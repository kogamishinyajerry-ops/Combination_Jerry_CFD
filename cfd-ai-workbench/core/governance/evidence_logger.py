"""
Evidence Logger — Structured evidence recording.

Ensures every gate decision, correction, and explanation is backed
by traceable evidence. Creates and manages EvidenceBundle objects.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from core.specs.evidence_bundle import (
    EvidenceBundle,
    EvidenceItem,
    EvidenceSource,
    EvidenceType,
)

logger = logging.getLogger(__name__)


class EvidenceLogger:
    """
    Centralized evidence recording service.

    Usage:
        el = EvidenceLogger(storage_path=Path("./evidence"))
        bundle = el.create_bundle("postprocess_output", "Evidence for Phase 1 report")
        el.add_metric(bundle, "pressure_drop", 150.3, "Pa", case_id="case_001")
        el.add_chart(bundle, "/path/to/chart.png", "Pressure contour", case_id="case_001")
        el.save(bundle)
    """

    def __init__(self, storage_path: Optional[Path] = None) -> None:
        self._storage_path = storage_path or Path("./workspace/evidence")
        self._bundles: dict[str, EvidenceBundle] = {}

    def create_bundle(
        self,
        name: str,
        description: str = "",
        related_spec_type: Optional[str] = None,
        related_spec_id: Optional[str] = None,
        gate_id: Optional[str] = None,
    ) -> EvidenceBundle:
        """Create a new evidence bundle."""
        bundle = EvidenceBundle(
            bundle_name=name,
            description=description,
            related_spec_type=related_spec_type,
            related_spec_id=related_spec_id,
            gate_id=gate_id,
        )
        self._bundles[bundle.spec_id] = bundle
        logger.debug(f"Created evidence bundle: {bundle.spec_id} — {name}")
        return bundle

    def add_metric(
        self,
        bundle: EvidenceBundle,
        metric_name: str,
        value: float,
        unit: str,
        *,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
        confidence: float = 1.0,
        source: EvidenceSource = EvidenceSource.SYSTEM_GENERATED,
    ) -> EvidenceItem:
        """Add a numeric metric to an evidence bundle."""
        item = EvidenceItem(
            item_id=f"metric_{metric_name}_{len(bundle.items)}",
            evidence_type=EvidenceType.METRIC,
            source=source,
            description=f"{metric_name}: {value} {unit}",
            value=value,
            data={"metric_name": metric_name, "unit": unit},
            case_id=case_id,
            session_id=session_id,
            confidence=confidence,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def add_chart(
        self,
        bundle: EvidenceBundle,
        chart_path: str,
        description: str,
        *,
        case_id: Optional[str] = None,
        session_id: Optional[str] = None,
        confidence: float = 1.0,
        source: EvidenceSource = EvidenceSource.SYSTEM_GENERATED,
    ) -> EvidenceItem:
        """Add a chart/visualization to an evidence bundle."""
        item = EvidenceItem(
            item_id=f"chart_{len(bundle.items)}",
            evidence_type=EvidenceType.CHART,
            source=source,
            description=description,
            artifact_path=chart_path,
            case_id=case_id,
            session_id=session_id,
            confidence=confidence,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def add_table(
        self,
        bundle: EvidenceBundle,
        table_data: dict,
        description: str,
        *,
        artifact_path: Optional[str] = None,
        case_id: Optional[str] = None,
        confidence: float = 1.0,
        source: EvidenceSource = EvidenceSource.SYSTEM_GENERATED,
    ) -> EvidenceItem:
        """Add a data table to an evidence bundle."""
        item = EvidenceItem(
            item_id=f"table_{len(bundle.items)}",
            evidence_type=EvidenceType.TABLE,
            source=source,
            description=description,
            data=table_data,
            artifact_path=artifact_path,
            case_id=case_id,
            confidence=confidence,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def add_log_excerpt(
        self,
        bundle: EvidenceBundle,
        log_text: str,
        description: str,
        *,
        case_id: Optional[str] = None,
        source: EvidenceSource = EvidenceSource.SYSTEM_GENERATED,
    ) -> EvidenceItem:
        """Add a log excerpt to an evidence bundle."""
        item = EvidenceItem(
            item_id=f"log_{len(bundle.items)}",
            evidence_type=EvidenceType.LOG_EXCERPT,
            source=source,
            description=description,
            text_content=log_text,
            case_id=case_id,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def add_engineer_statement(
        self,
        bundle: EvidenceBundle,
        statement: str,
        engineer_name: Optional[str] = None,
        *,
        case_id: Optional[str] = None,
    ) -> EvidenceItem:
        """Add an engineer's written rationale to an evidence bundle."""
        item = EvidenceItem(
            item_id=f"statement_{len(bundle.items)}",
            evidence_type=EvidenceType.ENGINEER_STATEMENT,
            source=EvidenceSource.ENGINEER_PROVIDED,
            description=f"Engineer statement: {statement[:80]}...",
            text_content=statement,
            data={"engineer": engineer_name} if engineer_name else None,
            case_id=case_id,
            verified=True,  # Engineer statements are inherently verified
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def add_benchmark_result(
        self,
        bundle: EvidenceBundle,
        benchmark_id: str,
        result_data: dict,
        description: str,
        *,
        passed: bool = True,
    ) -> EvidenceItem:
        """Add a golden benchmark comparison result."""
        item = EvidenceItem(
            item_id=f"benchmark_{benchmark_id}_{len(bundle.items)}",
            evidence_type=EvidenceType.BENCHMARK_RESULT,
            source=EvidenceSource.BENCHMARK,
            description=description,
            data={
                "benchmark_id": benchmark_id,
                "passed": passed,
                **result_data,
            },
            confidence=1.0 if passed else 0.3,
            verified=passed,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )
        bundle.add_item(item)
        return item

    def save(self, bundle: EvidenceBundle) -> Path:
        """Persist an evidence bundle to disk."""
        self._storage_path.mkdir(parents=True, exist_ok=True)
        file_path = self._storage_path / f"{bundle.spec_id}.json"
        file_path.write_text(bundle.model_dump_json(indent=2), encoding="utf-8")
        logger.info(f"Saved evidence bundle: {bundle.spec_id} → {file_path}")
        return file_path

    def load(self, spec_id: str) -> Optional[EvidenceBundle]:
        """Load an evidence bundle from disk."""
        file_path = self._storage_path / f"{spec_id}.json"
        if not file_path.exists():
            return None
        return EvidenceBundle.model_validate_json(
            file_path.read_text(encoding="utf-8")
        )

    def get_bundle(self, spec_id: str) -> Optional[EvidenceBundle]:
        """Get a bundle from memory or disk."""
        if spec_id in self._bundles:
            return self._bundles[spec_id]
        return self.load(spec_id)
