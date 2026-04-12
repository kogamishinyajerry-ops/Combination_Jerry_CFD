"""
Instruction Parser — Converts natural language to structured NLInstruction.

Two modes:
  1. Rule-based (default): Pattern matching for common CFD postprocess queries
  2. LLM-based (optional): Uses LLM API for complex/ambiguous queries

The rule-based parser handles ~80% of typical engineer queries.
The LLM parser handles the long tail of complex instructions.
"""

from __future__ import annotations

import logging
import re
import uuid
from typing import Optional

from .schemas import NLInstruction, ActionStepType

logger = logging.getLogger(__name__)


# =========================================================================
# Keyword mappings for rule-based parsing
# =========================================================================

# Field name mappings (bilingual)
_FIELD_KEYWORDS: dict[str, list[str]] = {
    "p": ["pressure", "压力", "p"],
    "U": ["velocity", "速度", "流速", "U"],
    "T": ["temperature", "温度", "T"],
    "k": ["turbulent kinetic energy", "湍动能", "k", "tke"],
    "epsilon": ["dissipation", "耗散率", "epsilon"],
    "omega": ["specific dissipation", "omega", "比耗散"],
    "nut": ["turbulent viscosity", "湍流粘性", "nut"],
    "phi": ["flux", "通量", "phi"],
    "rho": ["density", "密度", "rho"],
    "Ma": ["mach", "马赫", "Ma"],
    "yPlus": ["y+", "yplus", "y plus", "壁面y+"],
}

# Chart type mappings
_CHART_KEYWORDS: dict[str, list[str]] = {
    "contour": ["contour", "云图", "分布图", "等值线", "contour plot"],
    "line": ["line", "折线", "曲线", "profile", "剖面"],
    "bar": ["bar", "柱状", "柱形", "bar chart"],
    "vector": ["vector", "矢量", "arrow", "向量"],
    "streamline": ["streamline", "流线", "stream"],
    "scatter": ["scatter", "散点"],
    "histogram": ["histogram", "直方图", "分布"],
    "table": ["table", "表格", "数据表", "列表"],
    "residual": ["residual", "残差", "收敛"],
}

# Intent keywords
_INTENT_KEYWORDS: dict[str, list[str]] = {
    "compare": ["compare", "对比", "比较", "vs", "VS", "versus", "相对", "差异"],
    "visualize": ["show", "plot", "draw", "visualize", "给我", "画", "看看", "展示", "显示", "生成"],
    "extract": ["extract", "提取", "读取", "get", "取", "获取", "查看值"],
    "explain": ["explain", "解释", "说明", "分析", "why", "为什么", "原因"],
    "summarize": ["summarize", "总结", "概述", "汇总", "summary"],
}

# Comparison mode keywords
_COMPARISON_KEYWORDS: dict[str, list[str]] = {
    "overlay": ["overlay", "叠加", "重叠", "同一张图"],
    "side_by_side": ["side by side", "并排", "对照", "左右"],
    "delta": ["delta", "差值", "差", "偏差"],
}

# Common patch name patterns
_PATCH_KEYWORDS = [
    "inlet", "outlet", "wall", "top", "bottom", "left", "right",
    "front", "back", "symmetry", "farfield",
    "入口", "出口", "壁面", "顶部", "底部",
]


class InstructionParser:
    """
    Parses natural language postprocess instructions into structured form.

    Usage:
        parser = InstructionParser()
        instruction = parser.parse(
            "给我 inlet/outlet 压力对比",
            available_fields=["U", "p", "T"],
            available_patches=["inlet", "outlet", "wall"],
        )
    """

    def __init__(self, use_llm: bool = False, llm_client: object = None) -> None:
        self._use_llm = use_llm
        self._llm_client = llm_client

    def parse(
        self,
        text: str,
        *,
        available_fields: Optional[list[str]] = None,
        available_patches: Optional[list[str]] = None,
        available_sections: Optional[list[str]] = None,
    ) -> NLInstruction:
        """
        Parse a natural language instruction.

        Args:
            text: Raw instruction text
            available_fields: Fields available in the case
            available_patches: Patches available in the case
            available_sections: Sections/probes available

        Returns:
            Structured NLInstruction
        """
        available_fields = available_fields or []
        available_patches = available_patches or []
        available_sections = available_sections or []

        # Detect language
        language = self._detect_language(text)

        # Rule-based parsing
        instruction = self._rule_based_parse(
            text, language, available_fields, available_patches, available_sections
        )

        # If rule-based parsing has low confidence and LLM is available, use LLM
        if self._use_llm and instruction.parse_confidence < 0.5:
            llm_instruction = self._llm_parse(
                text, available_fields, available_patches
            )
            if llm_instruction and llm_instruction.parse_confidence > instruction.parse_confidence:
                instruction = llm_instruction

        # [GSD-3 Phase 3]: If STILL below threshold (meaning unknown intent), route to SimilarityEngine / ChromaDB
        print(f"DEBUG: parse_confidence={instruction.parse_confidence}")
        if instruction.parse_confidence < 0.6:
            try:
                from .golden_procedures import load_golden_database
                import json
                engine = load_golden_database()
                matches = engine.retrieve_similar(text, top_k=1)
                if matches:
                    best_match = matches[0]
                    # We accept Matches with some leniency for demonstration
                    gp = best_match["metadata"]
                    instruction.intent = gp.get("intent", "golden_run")
                    
                    fields_str = gp.get("suggested_fields", "")
                    instruction.target_fields = fields_str.split(",") if fields_str else []
                    
                    patches_str = gp.get("suggested_patches", "")
                    instruction.target_patches = patches_str.split(",") if patches_str else []
                    
                    steps_json = gp.get("steps_json", "[]")
                    try:
                        instruction.golden_steps = json.loads(steps_json)
                    except Exception:
                        instruction.golden_steps = []
                    
                    instruction.parse_confidence = 0.95
                    instruction.ambiguities.append(
                        f"[RAG] Mapped to Golden Procedure '{gp.get('procedure_name', 'Unknown')}' with distance {best_match.get('distance', 0):.2f}"
                    )
                else:
                    print("No matches returned from SimilarityEngine")
            except Exception as e:
                import traceback
                traceback.print_exc()
                logger.error(f"Failed to query SimilarityEngine RAG: {e}")

        return instruction

    def _detect_language(self, text: str) -> str:
        """Detect if the text is Chinese or English."""
        chinese_chars = len(re.findall(r"[\u4e00-\u9fff]", text))
        total = len(text.strip())
        if total == 0:
            return "en"
        return "zh" if chinese_chars / total > 0.2 else "en"

    def _rule_based_parse(
        self,
        text: str,
        language: str,
        available_fields: list[str],
        available_patches: list[str],
        available_sections: list[str],
    ) -> NLInstruction:
        """Parse using keyword matching rules."""
        text_lower = text.lower()

        # Detect intent
        intent = self._detect_intent(text_lower)

        # Detect target fields
        target_fields = self._detect_fields(text_lower, available_fields)

        # Detect target patches
        target_patches = self._detect_patches(text_lower, available_patches)

        # Detect chart type hint
        chart_type = self._detect_chart_type(text_lower)

        # Detect comparison mode
        comparison_mode = self._detect_comparison_mode(text_lower)

        # Detect sections
        target_sections = self._detect_sections(text_lower, available_sections)

        # Detect axis/location
        coordinate_axis = self._detect_axis(text_lower)
        location = self._detect_location(text_lower)

        # Calculate confidence
        confidence = self._calculate_confidence(
            intent, target_fields, target_patches, chart_type
        )

        # Detect ambiguities
        ambiguities = self._detect_ambiguities(
            text, intent, target_fields, target_patches, chart_type,
            available_fields, available_patches,
        )

        return NLInstruction(
            raw_text=text,
            language=language,
            intent=intent,
            target_fields=target_fields,
            target_patches=target_patches,
            target_sections=target_sections,
            chart_type_hint=chart_type,
            comparison_mode=comparison_mode,
            coordinate_axis=coordinate_axis,
            location=location,
            parse_confidence=confidence,
            ambiguities=ambiguities,
        )

    def _detect_intent(self, text: str) -> str:
        """Detect the primary intent from the text."""
        best_intent = "visualize"  # Default
        best_count = 0
        for intent, keywords in _INTENT_KEYWORDS.items():
            count = sum(1 for kw in keywords if kw in text)
            if count > best_count:
                best_count = count
                best_intent = intent
        return best_intent

    def _detect_fields(self, text: str, available: list[str]) -> list[str]:
        """Detect referenced field names."""
        detected = []
        for field_name, keywords in _FIELD_KEYWORDS.items():
            for kw in keywords:
                if kw.lower() in text:
                    if field_name not in detected:
                        detected.append(field_name)
                    break

        # Also check for exact matches with available fields
        for field in available:
            if field.lower() in text and field not in detected:
                detected.append(field)

        return detected

    def _detect_patches(self, text: str, available: list[str]) -> list[str]:
        """Detect referenced boundary patches."""
        detected = []

        # Check against available patches first (exact match)
        for patch in available:
            if patch.lower() in text:
                detected.append(patch)

        # Check common keywords
        if not detected:
            for kw in _PATCH_KEYWORDS:
                if kw.lower() in text:
                    # Find matching available patch
                    for patch in available:
                        if kw.lower() in patch.lower() and patch not in detected:
                            detected.append(patch)

        return detected

    def _detect_chart_type(self, text: str) -> Optional[str]:
        """Detect desired chart/visualization type."""
        for chart_type, keywords in _CHART_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return chart_type
        return None

    def _detect_comparison_mode(self, text: str) -> Optional[str]:
        """Detect comparison mode if comparing."""
        for mode, keywords in _COMPARISON_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    return mode
        return None

    def _detect_sections(self, text: str, available: list[str]) -> list[str]:
        """Detect cross-section or probe references."""
        detected = []
        for section in available:
            if section.lower() in text:
                detected.append(section)

        # Also detect positional patterns like "x=0.5", "y=1.0"
        pos_pattern = re.findall(r"[xyz]\s*=\s*[\d.]+", text)
        detected.extend(pos_pattern)

        return detected

    def _detect_axis(self, text: str) -> Optional[str]:
        """Detect coordinate axis references."""
        for axis in ["x", "y", "z"]:
            patterns = [f"{axis}方向", f"{axis}-axis", f"{axis} axis", f"along {axis}"]
            for p in patterns:
                if p in text:
                    return axis
        return None

    def _detect_location(self, text: str) -> Optional[str]:
        """Detect spatial location references."""
        # Pattern: "at x=N", "在 x=N 处"
        match = re.search(r"(?:at|在)\s*([xyz]\s*=\s*[\d.]+)", text)
        if match:
            return match.group(1)
        return None

    def _calculate_confidence(
        self,
        intent: str,
        fields: list[str],
        patches: list[str],
        chart_type: Optional[str],
    ) -> float:
        """Calculate parse confidence based on extracted information."""
        score = 0.3  # Base confidence for having an intent

        if fields:
            score += 0.25
        if patches:
            score += 0.15
        if chart_type:
            score += 0.15
        if intent != "visualize":  # Non-default intent means more signal
            score += 0.15

        return min(score, 1.0)

    def _detect_ambiguities(
        self,
        text: str,
        intent: str,
        fields: list[str],
        patches: list[str],
        chart_type: Optional[str],
        available_fields: list[str],
        available_patches: list[str],
    ) -> list[str]:
        """Detect potential ambiguities in the instruction."""
        ambiguities = []

        if not fields:
            ambiguities.append(
                "No specific field detected. "
                f"Available fields: {available_fields[:5]}"
            )

        if intent == "compare" and len(patches) < 2:
            ambiguities.append(
                "Comparison intent detected but fewer than 2 patches specified. "
                f"Available: {available_patches[:5]}"
            )

        if not chart_type and intent == "visualize":
            ambiguities.append(
                "No specific visualization type detected. "
                "Will default to line chart for 1D data, contour for 2D."
            )

        return ambiguities

    def _llm_parse(
        self,
        text: str,
        available_fields: list[str],
        available_patches: list[str],
    ) -> Optional[NLInstruction]:
        """Parse using LLM (placeholder for LLM integration)."""
        # TODO: Integrate with LLM API when configured
        logger.debug("LLM parsing not yet configured, using rule-based only")
        return None
