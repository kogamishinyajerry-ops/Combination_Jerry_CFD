"""
LLM-backed Instruction Parser.

Uses standard HTTP requests to interface with OpenAI-compatible
or Anthropic API endpoints. Falls back to the rule-based parser
if the LLM fails or is not configured.
"""

from __future__ import annotations

import json
import logging
import os
from typing import Optional

import requests

from .schemas import NLInstruction
from .instruction_parser import InstructionParser as RuleBasedParser

logger = logging.getLogger(__name__)


class LLMParser:
    """Parses natural language instructions using an LLM API."""

    def __init__(self):
        self.rule_fallback = RuleBasedParser()
        
        # Configuration
        self.provider = os.getenv("LLM_PROVIDER", "openai").lower()
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        self.model = os.getenv("LLM_MODEL", "gpt-4-turbo-preview")

    def is_configured(self) -> bool:
        """Check if LLM is minimally configured."""
        if self.provider == "ollama":
            return bool(self.base_url)  # Ollama doesn't strictly need a key
        return bool(self.api_key)

    def parse(
        self,
        instruction_text: str,
        available_fields: list[str],
        available_patches: list[str],
    ) -> NLInstruction:
        """Parse instruction using LLM, fallback to rules if needed."""
        if not self.is_configured():
            logger.warning("LLM not configured. Falling back to rule-based parser.")
            return self.rule_fallback.parse(instruction_text, available_fields, available_patches)

        try:
            return self._call_llm(instruction_text, available_fields, available_patches)
        except Exception as e:
            logger.error(f"LLM parsing failed: {e}. Falling back to rules.")
            return self.rule_fallback.parse(instruction_text, available_fields, available_patches)

    def _build_prompt(
        self,
        text: str,
        fields: list[str],
        patches: list[str],
    ) -> str:
        """Build the system prompt for the LLM."""
        return f"""You are a specialized CFD post-processing intent parser.
Your job is to extract the user's intent from the following natural language instruction.
You must output ONLY a valid JSON object, with no markdown formatting or extra text.

Available Fields in CFD case: {json.dumps(fields)}
Available Patches (boundaries) in CFD case: {json.dumps(patches)}

Allowed intents: "compare", "visualize", "extract", "contour", "explain"
Allowed chart_type_hints: "bar", "line", "residual", or null

User Instruction: "{text}"

Output JSON must follow this schema:
{{
  "intent": "compare",
  "target_fields": ["p", "U"],
  "target_patches": ["inlet"],
  "chart_type_hint": "bar",
  "parse_confidence": 0.95
}}
"""

    def _call_llm(
        self,
        text: str,
        fields: list[str],
        patches: list[str],
    ) -> NLInstruction:
        """Make the HTTP request to the LLM API."""
        prompt = self._build_prompt(text, fields, patches)

        if self.provider == "anthropic":
            return self._call_anthropic(prompt)
        else:
            return self._call_openai_compatible(prompt)

    def _call_openai_compatible(self, prompt: str) -> NLInstruction:
        """Call OpenAI or compatible (Ollama, vLLM) endpoint."""
        url = f"{self.base_url.rstrip('/')}/chat/completions"
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }
        payload = {
            "model": self.model,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.0,
            "response_format": {"type": "json_object"}
        }

        # For Ollama compatibility
        if self.provider == "ollama":
            payload.pop("response_format", None)
            headers.pop("Authorization", None)
            payload["format"] = "json"

        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()
        
        data = response.json()
        content = data["choices"][0]["message"]["content"]
        
        parsed = json.loads(content)
        return NLInstruction(**parsed)

    def _call_anthropic(self, prompt: str) -> NLInstruction:
        """Call Anthropic API."""
        url = "https://api.anthropic.com/v1/messages"
        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json"
        }
        payload = {
            "model": self.model,
            "max_tokens": 1024,
            "messages": [
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.0
        }

        response = requests.post(url, headers=headers, json=payload, timeout=15)
        response.raise_for_status()

        data = response.json()
        content = data["content"][0]["text"]
        
        # Strip potential markdown block
        content = content.replace("```json", "").replace("```", "").strip()
        parsed = json.loads(content)
        return NLInstruction(**parsed)
