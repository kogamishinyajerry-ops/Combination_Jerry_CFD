"""
Message Schema for Agent Communication

Following MetaGPT's message patterns for inter-agent communication.
"""

from __future__ import annotations

import json
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Set
from pydantic import BaseModel, Field


class MessageRoute(str, Enum):
    """Message routing destinations"""
    TO_SELF = "self"
    TO_ALL = "all"
    TO_PM = "ProjectManager"
    TO_ARCHITECT = "Architect"
    TO_CODER = "Coder"
    TO_EVALUATOR = "Evaluator"


class MessageType(str, Enum):
    """Types of messages between agents"""
    REQUIREMENT = "requirement"          # User requirement
    PRD = "prd"                          # Product Requirements Document
    SPEC = "spec"                        # System Specification
    TASK = "task"                        # Task assignment
    CODE = "code"                        # Code implementation
    REVIEW = "review"                    # Code review
    TEST = "test"                        # Test results
    REPORT = "report"                    # Progress report
    ARCHIVE = "archive"                  # Project archive
    ERROR = "error"                      # Error report


class Message(BaseModel):
    """
    Message passed between agents in the team.

    Following MetaGPT's message schema with cause_by for routing.
    """
    id: str = Field(default_factory=lambda: f"msg_{datetime.now().timestamp()}")
    content: str = Field(default="", description="Message content/text")
    instruct_content: Optional[Dict[str, Any]] = Field(default=None, description="Structured instruction content")
    cause_by: str = Field(default="", description="Which action caused this message")
    sent_from: str = Field(default="", description="Which role sent this message")
    send_to: str = Field(default="", description="Which role should receive this (empty = broadcast)")
    msg_type: MessageType = Field(default=MessageType.REQUIREMENT)
    timestamp: datetime = Field(default_factory=datetime.now)
    metadata: Dict[str, Any] = Field(default_factory=dict)

    class Config:
        use_enum_values = True

    @classmethod
    def create_message(
        cls,
        content: str,
        msg_type: MessageType,
        sent_from: str,
        send_to: str = "",
        cause_by: str = "",
        instruct_content: Optional[Dict[str, Any]] = None,
    ) -> "Message":
        """Factory method to create a message"""
        return cls(
            content=content,
            msg_type=msg_type,
            sent_from=sent_from,
            send_to=send_to,
            cause_by=cause_by,
            instruct_content=instruct_content,
        )

    def to_json(self) -> str:
        """Serialize to JSON string"""
        return self.model_dump_json()

    @classmethod
    def from_json(cls, json_str: str) -> "Message":
        """Deserialize from JSON string"""
        return cls.model_validate_json(json_str)


class MessageQueue:
    """
    Thread-safe message queue for agent communication.

    Each agent has its own inbox queue for receiving messages.
    """

    def __init__(self, max_size: int = 100):
        self._queue: List[Message] = []
        self._max_size = max_size
        self._lock = __import__("threading").Lock()

    def put(self, message: Message) -> bool:
        """Add a message to the queue. Returns False if queue is full."""
        with self._lock:
            if len(self._queue) >= self._max_size:
                return False
            self._queue.append(message)
            return True

    def get(self) -> Optional[Message]:
        """Get and remove the first message from the queue."""
        with self._lock:
            if not self._queue:
                return None
            return self._queue.pop(0)

    def peek(self) -> Optional[Message]:
        """View the first message without removing it."""
        with self._lock:
            if not self._queue:
                return None
            return self._queue[0]

    def get_all(self) -> List[Message]:
        """Get all messages in the queue."""
        with self._lock:
            messages = self._queue.copy()
            return messages

    def clear(self):
        """Clear all messages."""
        with self._lock:
            self._queue.clear()

    def is_empty(self) -> bool:
        """Check if queue is empty."""
        with self._lock:
            return len(self._queue) == 0

    def size(self) -> int:
        """Get number of messages in queue."""
        with self._lock:
            return len(self._queue)


class ConversationContext(BaseModel):
    """
    Shared context for a development conversation/phase.

    This holds the shared state that all agents can access.
    """
    phase: str = Field(default="", description="Current phase name")
    requirement: str = Field(default="", description="User requirement")
    prd: str = Field(default="", description="Product Requirements Document")
    spec: str = Field(default="", description="System specification")
    tasks: List[Dict[str, Any]] = Field(default_factory=list, description="Task list")
    completed_tasks: List[str] = Field(default_factory=list, description="Completed task IDs")
    failed_tasks: List[str] = Field(default_factory=list, description="Failed task IDs")
    code_changes: Dict[str, str] = Field(default_factory=dict, description="File path -> content mapping")
    test_results: Dict[str, bool] = Field(default_factory=dict, description="Test name -> passed")
    issues: List[str] = Field(default_factory=list, description="Issues found during development")
    budget_used: float = Field(default=0.0, description="Budget consumed so far")
    round_count: int = Field(default=0, description="Current simulation round")

    def add_issue(self, issue: str):
        """Add an issue to the context"""
        self.issues.append(issue)

    def mark_task_complete(self, task_id: str):
        """Mark a task as completed"""
        if task_id not in self.completed_tasks:
            self.completed_tasks.append(task_id)

    def mark_task_failed(self, task_id: str):
        """Mark a task as failed"""
        if task_id not in self.failed_tasks:
            self.failed_tasks.append(task_id)

    def to_json(self) -> str:
        """Serialize to JSON"""
        return self.model_dump_json(indent=2)
