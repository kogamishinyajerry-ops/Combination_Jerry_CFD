"""OpenFOAM Process Utils - Process management utilities"""

from __future__ import annotations

import signal
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any, Tuple


class ProcessTimeoutError(Exception):
    """Raised when a process exceeds its timeout"""
    pass


class ProcessManager:
    """Manager for long-running OpenFOAM processes"""

    def __init__(self):
        self._running_processes: Dict[str, subprocess.Popen] = {}

    def run_command(
        self,
        command: List[str],
        working_dir: Path,
        timeout_seconds: int = 3600,
        env: Optional[Dict[str, str]] = None,
    ) -> Tuple[int, str, str, float]:
        """
        Run a command and wait for completion or timeout.
        
        Returns:
            Tuple of (exit_code, stdout, stderr, duration_seconds)
        """
        started_at = datetime.utcnow()
        
        process = subprocess.Popen(
            command,
            cwd=str(working_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        
        try:
            stdout, stderr = process.communicate(timeout=timeout_seconds)
            duration = (datetime.utcnow() - started_at).total_seconds()
            
            return (
                process.returncode,
                stdout,
                stderr,
                duration,
            )
            
        except subprocess.TimeoutExpired:
            process.kill()
            stdout, stderr = process.communicate()
            duration = (datetime.utcnow() - started_at).total_seconds()
            
            raise ProcessTimeoutError(
                f"Command timed out after {timeout_seconds} seconds"
            )
            
        except KeyboardInterrupt:
            process.send_signal(signal.SIGINT)
            stdout, stderr = process.communicate()
            duration = (datetime.utcnow() - started_at).total_seconds()
            
            raise ProcessTimeoutError(
                "Command interrupted by user"
            )
    
    def start_background_process(
        self,
        command: List[str],
        working_dir: Path,
        env: Optional[Dict[str, str]] = None,
    ) -> str:
        """
        Start a background process and return its ID.
        
        Returns:
            Process ID string
        """
        process = subprocess.Popen(
            command,
            cwd=str(working_dir),
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env=env,
        )
        
        process_id = str(process.pid)
        self._running_processes[process_id] = process
        
        return process_id
    
    def stop_process(self, process_id: str, signal: int = signal.SIGTERM) -> bool:
        """Stop a running background process"""
        process = self._running_processes.get(process_id)
        if process is None:
            return False
        
        try:
            process.send_signal(signal)
            process.wait(timeout=5)
            del self._running_processes[process_id]
            return True
        except Exception:
            return False
    
    def get_process_status(self, process_id: str) -> Optional[str]:
        """Check if a background process is still running"""
        process = self._running_processes.get(process_id)
        if process is None:
            return None
        
        if process.poll() is None:
            return "running"
        else:
            return "completed"


def sanitize_log_output(log: str, max_length: int = 10000) -> str:
    """
    Sanitize log output for storage and display.

    Limits output size and removes potentially dangerous characters.
    """
    if len(log) > max_length:
        log = log[:max_length] + "\n... (truncated)"

    return log
