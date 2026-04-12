"""
OpenFOAM Asynchronous Execution Manager.

Provides a non-blocking invocation wrapper for CFD binaries
with buffered stdout heuristic crash detection.
"""

from __future__ import annotations

import asyncio
import logging
import re
from typing import AsyncGenerator, Callable, Dict, List, Optional, Tuple

logger = logging.getLogger(__name__)


class LogMonitorWorker:
    """Consumes streamed log lines and performs heuristic crash detection."""

    CRITICAL_PATTERNS = [
        re.compile(r"FOAM FATAL ERROR", re.IGNORECASE),
        re.compile(r"Floating point exception", re.IGNORECASE),
        re.compile(r"\[[0-9]+\] #0  Foam::error::printStack", re.IGNORECASE)
    ]
    
    CONTINUITY_PATTERN = re.compile(r"time step continuity errors : sum local = ([0-9.eE+-]+)")
    MAX_CONTINUITY_ERROR = 1e6

    def __init__(self):
        self.diverged = False
        self.reason = ""
        self.log_buffer: List[str] = []
        self.max_buffer_size = 200

    def analyze_line(self, line: str) -> bool:
        """
        Analyzes a single stdout line.
        Returns True if a crash/divergence pattern is found.
        """
        self.log_buffer.append(line)
        if len(self.log_buffer) > self.max_buffer_size:
            self.log_buffer.pop(0)

        # 1. Fatal errors
        for pattern in self.CRITICAL_PATTERNS:
            if pattern.search(line):
                self.diverged = True
                self.reason = f"Fatal Regex Match: {line.strip()}"
                return True

        # 2. Continuity Error threshold check
        match = self.CONTINUITY_PATTERN.search(line)
        if match:
            val_str = match.group(1)
            try:
                if float(val_str) > self.MAX_CONTINUITY_ERROR:
                    self.diverged = True
                    self.reason = f"Continuity error exceeded limit: {val_str}"
                    return True
            except ValueError:
                pass

        return False

    def get_diagnostic_chunk(self) -> str:
        """Returns the tail end of the log to be sent to LLMParser."""
        return "\n".join(self.log_buffer)


class OpenFOAMExecutionManager:
    """Manages asynchronous subprocess executions for OpenFOAM tools."""

    def __init__(self, workspace_dir: str):
        self.cwd = workspace_dir

    async def execute_binary(self, executable: str, args: List[str]) -> Tuple[bool, int, str]:
        """
        Runs an OpenFOAM executable asymptotically.
        Pipes stdout/stderr together into the LogMonitorWorker.
        Returns: (Success Boolean, Return Code, Diagnostic Output)
        """
        logger.info(f"Invoking {executable} {' '.join(args)} in {self.cwd}")
        
        monitor = LogMonitorWorker()
        
        try:
            process = await asyncio.create_subprocess_exec(
                executable,
                *args,
                cwd=self.cwd,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.STDOUT
            )
            
            # Read line-by-line
            while True:
                line_bytes = await process.stdout.readline()
                if not line_bytes:
                    break
                    
                line_str = line_bytes.decode('utf-8', errors='replace')
                # Check for heuristic crash
                if monitor.analyze_line(line_str):
                    logger.warning(f"Divergence detected in {executable}. Terminating.")
                    try:
                        process.terminate()
                    except ProcessLookupError:
                        pass
                    break

            # Wait for cleanup
            await process.wait()
            
            return_code = process.returncode
            diagnostic = monitor.get_diagnostic_chunk()
            
            # Subprocess might be killed (-15 or -9), so return_code might be negative
            # or it ended gracefully but OpenFOAM threw a Soft exit code.
            success = (return_code == 0) and not monitor.diverged
            
            if monitor.diverged:
                diagnostic = f"Diverged early. Reason: {monitor.reason}\n\nLast Log Buffer:\n{diagnostic}"
                
            return success, return_code, diagnostic
            
        except FileNotFoundError:
            logger.error(f"Binary {executable} not found in PATH.")
            return False, 127, f"Binary {executable} not found in PATH."
        except Exception as e:
            logger.error(f"Execution failed: {str(e)}")
            return False, -1, str(e)
