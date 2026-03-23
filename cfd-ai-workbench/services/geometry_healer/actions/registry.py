"""Healing action registry with lightweight fallback actions."""

from __future__ import annotations

from typing import Any, Optional, Type

from .base import BaseHealingAction, HealingActionContext, HealingActionResult
from ..schemas import HealingActionType


class _FallbackAction(BaseHealingAction):
    """No-op healing action used for Step 3 skeleton wiring."""

    action_type = HealingActionType.HEAL_SHAPES
    name = "Fallback Action"
    description = "No-op placeholder action"
    supported_issue_types: list[str] = []

    def execute(self, context: HealingActionContext) -> HealingActionResult:
        self._start_timer()
        return self.create_success_result(
            f"{self.action_type.value} completed",
            affected_count=0,
            after_metrics={
                "is_ready": True if self.action_type == HealingActionType.RESIDUAL_RECHECK else None,
                "blocking_failures": [],
            } if self.action_type == HealingActionType.RESIDUAL_RECHECK else {},
            output_shape=context.shape,
        )


class HealingActionRegistry:
    """Central registry for healing actions."""

    _actions: dict[str, Type[BaseHealingAction]] = {}

    @classmethod
    def bootstrap(cls) -> None:
        """Register the minimal Step 3 fallback actions once."""
        if cls._actions:
            return
        for action_type in HealingActionType:
            action_class = type(
                f"{action_type.value.title().replace('_', '')}Action",
                (_FallbackAction,),
                {"action_type": action_type, "name": action_type.value.replace("_", " ").title()},
            )
            cls._actions[action_type.value] = action_class

    @classmethod
    def get(cls, action_type: str) -> Optional[Type[BaseHealingAction]]:
        cls.bootstrap()
        return cls._actions.get(action_type)

    @classmethod
    def get_action(cls, action_type: HealingActionType | str) -> Optional[BaseHealingAction]:
        cls.bootstrap()
        key = action_type.value if isinstance(action_type, HealingActionType) else action_type
        action_class = cls._actions.get(key)
        return action_class({}) if action_class else None

    @classmethod
    def create(cls, action_type: str, config: dict[str, Any]) -> BaseHealingAction:
        cls.bootstrap()
        action_class = cls._actions.get(action_type)
        if action_class is None:
            raise ValueError(f"Healing action '{action_type}' not found")
        return action_class(config)

    @staticmethod
    def create_context(**kwargs: Any) -> HealingActionContext:
        """Build a healing action context."""
        return HealingActionContext(**kwargs)

    @classmethod
    def list_actions(cls) -> list[str]:
        cls.bootstrap()
        return list(cls._actions.keys())


def register_healing_action(action_class: Type[BaseHealingAction]) -> Type[BaseHealingAction]:
    """Register a custom healing action class."""
    HealingActionRegistry.bootstrap()
    HealingActionRegistry._actions[action_class.action_type.value] = action_class
    return action_class
