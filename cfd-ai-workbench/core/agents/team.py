"""
Team Orchestration for OpenClaw Multi-Agent System

The Team class manages a group of agents and coordinates their activities.
Following MetaGPT's Team class pattern.

Usage:
    team = Team()
    team.hire([ProjectManager(), Architect(), Coder(), Evaluator()])
    team.invest(budget=10.0)
    await team.run("Phase 5: Implement testing framework")
"""

from __future__ import annotations

import asyncio
import logging
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set

from .messages import ConversationContext, Message, MessageQueue, MessageType
from .roles import (
    Action,
    Architect,
    CoordinatedRole,
    Coder,
    Evaluator,
    ProjectManager,
    Role,
)


logger = logging.getLogger(__name__)


class NoBudgetException(Exception):
    """Raised when team runs out of budget"""
    pass


class TeamIdleException(Exception):
    """Raised when all roles are idle and no more work can be done"""
    pass


class Team:
    """
    Team: Manages multiple agent roles and coordinates their activities.

    Following MetaGPT's Team architecture:
    - Shared context for all agents
    - Message-based communication
    - Budget management for simulation rounds

    Attributes:
        roles: Dictionary of role_name -> Role instances
        context: Shared conversation context
        investment: Budget for the simulation (in AI cost units)
    """

    def __init__(
        self,
        context: Optional[ConversationContext] = None,
        roles: Optional[List[Role]] = None,
    ):
        """
        Initialize a team.

        Args:
            context: Shared conversation context (created if None)
            roles: Initial list of roles to hire
        """
        self.context = context or ConversationContext()
        self.roles: Dict[str, Role] = {}
        self.investment: float = 10.0
        self.budget_used: float = 0.0
        self.idea: str = ""
        self._history: List[Message] = []

        # Add roles if provided
        if roles:
            self.hire(roles)

        # Set up each role with team reference
        for role_name, role in self.roles.items():
            if isinstance(role, CoordinatedRole):
                role.set_team(self)

        logger.info(f"Team initialized with roles: {list(self.roles.keys())}")

    def hire(self, roles: List[Role]):
        """
        Hire roles to cooperate.

        Args:
            roles: List of Role instances to add to the team
        """
        for role in roles:
            if isinstance(role, CoordinatedRole):
                role.set_team(self)
            self.roles[role.name] = role
            logger.info(f"Hired: {role.name} ({role.profile})")

    @property
    def cost_manager(self):
        """Get cost manager for budget tracking"""
        return self

    def invest(self, budget: float):
        """
        Invest budget in the team simulation.

        Args:
            budget: Amount of budget to allocate
        """
        self.investment = budget
        self.budget_used = 0.0
        logger.info(f"Investment: ${budget}")

    def _check_balance(self):
        """Check if team has remaining budget"""
        if self.budget_used >= self.investment:
            raise NoBudgetException(
                f"Insufficient funds: used ${self.budget_used:.2f} of ${self.investment:.2f}"
            )

    def get_role(self, name: str) -> Optional[Role]:
        """
        Get a role by name.

        Args:
            name: Name of the role

        Returns:
            Role instance or None if not found
        """
        return self.roles.get(name)

    def get_role_names(self) -> List[str]:
        """Get list of all role names"""
        return list(self.roles.keys())

    def send_message(self, role_name: str, message: Message) -> bool:
        """
        Send a message to a specific role.

        Args:
            role_name: Name of the target role
            message: Message to send

        Returns:
            True if message was delivered
        """
        role = self.roles.get(role_name)
        if role is None:
            logger.warning(f"Cannot send message: role '{role_name}' not found")
            return False

        message.send_to = role_name
        result = role.receive(message)
        if result:
            logger.debug(f"Message sent to {role_name}: {message.msg_type}")
        return result

    def broadcast(self, message: Message) -> int:
        """
        Broadcast a message to all roles.

        Args:
            message: Message to broadcast

        Returns:
            Number of roles that received the message
        """
        count = 0
        for role_name, role in self.roles.items():
            msg_copy = Message(
                content=message.content,
                msg_type=message.msg_type,
                sent_from=message.sent_from,
                send_to=role_name,
                cause_by=message.cause_by,
                instruct_content=message.instruct_content,
                metadata=message.metadata.copy(),
            )
            if role.receive(msg_copy):
                count += 1

        logger.debug(f"Broadcast to {count} roles: {message.msg_type}")
        return count

    def is_idle(self) -> bool:
        """Check if all roles are idle (no pending messages)"""
        return all(role.is_idle for role in self.roles.values())

    def get_active_roles(self) -> List[str]:
        """Get list of role names that have pending work"""
        return [name for name, role in self.roles.items() if not role.is_idle]

    def _publish_requirement(self, idea: str):
        """Publish a user requirement to the team"""
        message = Message.create_message(
            content=idea,
            msg_type=MessageType.REQUIREMENT,
            sent_from="User",
            cause_by="UserRequirement",
        )
        self._history.append(message)
        self.broadcast(message)
        self.context.requirement = idea
        logger.info(f"Published requirement: {idea[:100]}...")

    async def _run_round(self, round_num: int) -> bool:
        """
        Run one round of the simulation.

        Each role gets a chance to react to messages.

        Args:
            round_num: Current round number

        Returns:
            True if any work was done, False if all roles idle
        """
        work_done = False

        logger.debug(f"--- Round {round_num} ---")

        # Give each role a chance to act
        for role_name, role in self.roles.items():
            if role.is_idle:
                continue

            try:
                # React to messages
                response = await role.react()
                if response:
                    work_done = True
                    self._history.append(response)

                    # Route response to appropriate recipient
                    if response.send_to:
                        self.send_message(response.send_to, response)
                    else:
                        # Broadcast if no specific recipient
                        self.broadcast(response)

                    # Track cost
                    self.budget_used += 0.01  # Small cost per action

            except Exception as e:
                logger.error(f"[{role_name}] Error during reaction: {e}")

        return work_done

    async def run(
        self,
        n_round: int = 10,
        idea: str = "",
        auto_archive: bool = True,
    ) -> List[Message]:
        """
        Run the team simulation until target rounds or no budget.

        Args:
            n_round: Maximum number of rounds to run
            idea: Initial requirement/idea to start with
            auto_archive: Whether to archive on completion

        Returns:
            List of all messages in the run history
        """
        if idea:
            self.idea = idea
            self._publish_requirement(idea)

        logger.info(f"Starting team run: {n_round} rounds, budget=${self.investment}")

        rounds_remaining = n_round

        while rounds_remaining > 0:
            # Check balance
            self._check_balance()

            # Check if all roles are idle
            if self.is_idle() and self._history:
                logger.debug("All roles idle, stopping early")
                break

            # Run one round
            rounds_remaining -= 1
            self.context.round_count += 1

            work_done = await self._run_round(self.context.round_count)

            if not work_done and self.is_idle():
                logger.debug("No work done and all idle, stopping")
                break

            # Log progress
            if self.context.round_count % 5 == 0:
                logger.info(
                    f"Round {self.context.round_count}: "
                    f"active={len(self.get_active_roles())}, "
                    f"budget=${self.budget_used:.2f}"
                )

        logger.info(f"Team run complete: {self.context.round_count} rounds, ${self.budget_used:.2f} used")

        if auto_archive:
            self._archive()

        return self._history

    def _archive(self):
        """Archive the team state and history"""
        # In a full implementation, this would serialize state to disk
        logger.info(f"Archiving: {len(self._history)} messages, {len(self.context.tasks)} tasks")

    def get_history(self) -> List[Message]:
        """Get the message history"""
        return self._history.copy()

    def get_context(self) -> ConversationContext:
        """Get the shared context"""
        return self.context

    def get_summary(self) -> Dict[str, Any]:
        """Get a summary of the team's state"""
        return {
            "roles": self.get_role_names(),
            "rounds": self.context.round_count,
            "budget_used": self.budget_used,
            "budget_remaining": self.investment - self.budget_used,
            "tasks_total": len(self.context.tasks),
            "tasks_completed": len(self.context.completed_tasks),
            "tasks_failed": len(self.context.failed_tasks),
            "issues": len(self.context.issues),
            "messages": len(self._history),
        }

    def __repr__(self) -> str:
        return f"<Team(roles={list(self.roles.keys())}, rounds={self.context.round_count})>"


async def run_cfd_phase(
    phase: str,
    requirements: str,
    roles: Optional[List[Role]] = None,
    budget: float = 10.0,
) -> Dict[str, Any]:
    """
    Convenience function to run a development phase with the team.

    Args:
        phase: Phase name (e.g., "Phase 5: Testing & QA")
        requirements: Detailed requirements for this phase
        roles: List of roles (uses defaults if None)
        budget: Budget to allocate

    Returns:
        Dictionary with team summary and history
    """
    # Default roles
    if roles is None:
        roles = [
            ProjectManager(),
            Architect(),
            Coder(),
            Evaluator(),
        ]

    # Create team
    team = Team()
    team.hire(roles)
    team.invest(budget)

    # Set phase in context
    team.context.phase = phase

    # Run the phase
    idea = f"{phase}\n\n{requirements}"
    history = await team.run(n_round=15, idea=idea)

    return {
        "phase": phase,
        "summary": team.get_summary(),
        "history": history,
        "context": team.get_context(),
    }
