"""
Log Analyzer module using LLM for Crash Diagnostics.
"""

import json
import logging
import os
import requests
from typing import Optional, Dict

logger = logging.getLogger(__name__)

class CrashDiagnosticParser:
    """Analyzes tail-end outputs from collapsed CFD runs to classify divergence."""

    def __init__(self):
        self.provider = os.getenv("LLM_PROVIDER", "openai").lower()
        self.api_key = os.getenv("LLM_API_KEY", "")
        self.base_url = os.getenv("LLM_BASE_URL", "https://api.openai.com/v1")
        self.model = os.getenv("LLM_MODEL", "gpt-4-turbo-preview")

    def is_configured(self) -> bool:
        if self.provider == "ollama":
            return bool(self.base_url)
        return bool(self.api_key)

    def parse_diagnostic(self, tool_name: str, log_chunk: str) -> Dict:
        """Parse raw crash log into a structured JSON heuristic reasoning."""
        if not self.is_configured():
            logger.warning("CrashDiagnosticParser LLM not configured, skipping explicit reasoning.")
            return {"primary_cause": "Unknown", "remediation": "Check logs manually.", "confidence": 0.0}

        prompt = f"""You are an OpenFOAM diagnostic assistant.
The tool `{tool_name}` failed. Here is the last known output tail:
```
{log_chunk}
```
Analyze the failure and output ONLY a valid JSON object matching exactly this schema:
{{
  "primary_cause": "Short string identifying the root error (e.g. 'Mesh non-orthogonality', 'Courant > 1', 'Floating point exception')",
  "remediation": "Short string suggesting next steps (e.g. 'Lower timestep', 'Refine mesh at boundary X')",
  "confidence": 0.0 to 1.0 floating point
}}
"""
        try:
            url = f"{self.base_url.rstrip('/')}/chat/completions"
            headers = {"Content-Type": "application/json"}
            if self.provider != "ollama":
                headers["Authorization"] = f"Bearer {self.api_key}"
                
            payload = {
                "model": self.model,
                "messages": [{"role": "user", "content": prompt}],
                "temperature": 0.0,
                "response_format": {"type": "json_object"}
            }
            if self.provider == "ollama":
                payload.pop("response_format", None)
                payload["format"] = "json"

            resp = requests.post(url, headers=headers, json=payload, timeout=20)
            resp.raise_for_status()
            
            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            return json.loads(content)
            
        except Exception as e:
            logger.error(f"Error parsing crash diagnostics: {e}")
            return {"primary_cause": "LLM Analysis Failed", "remediation": "", "confidence": 0.0}

