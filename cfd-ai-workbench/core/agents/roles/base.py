"""
Base Role Class for OpenClaw Agents

Following MetaGPT's Role pattern with:
- observe: Receive and filter messages from other agents
- think: Decide what action to take based on observations
- act: Execute the chosen action and produce a response

Each role has:
- name: Agent identifier
- profile: Role type description
- goal: What this role aims to achieve
- constraints: Operating constraints/boundaries
- actions: List of actions this role can perform
- messages: Inbox for receiving messages
"""

from __future__ import annotations

import logging
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any, Callable, Dict, List, Optional, Set, Type
import threading

from ..messages import Message, MessageQueue, MessageType, ConversationContext


logger = logging.getLogger(__name__)


class Action(ABC):
    """
    Base class for agent actions.

    An action is something a role DOES (not a state).
    """

    name: str = "BaseAction"
    description: str = "A base action"

    def __init__(self, context: Optional[ConversationContext] = None):
        self.context = context

    @abstractmethod
    async def run(self) -> Message:
        """
        Execute the action.

        Returns:
            Message: The result of the action
        """
        pass


class Role(ABC):
    """
    Base class for all agent roles.

    Following MetaGPT's Role architecture:
    - Roles have a react() loop: observe -> think -> act
    - Roles communicate via messages
    - Roles can watch for specific message types
    """

    name: str = "BaseRole"
    profile: str = "Base Role"
    goal: str = "Complete assigned tasks"
    constraints: str = "Follow best practices"

    # Subscribed message types (what this role is interested in)
    subscribed_types: Set[MessageType] = set()

    # Subscribed senders (who this role receives messages from)
    subscribed_from: Set[str] = set()

    def __init__(
        self,
        context: Optional[ConversationContext] = None,
        message_queue: Optional[MessageQueue] = None,
    ):
        """
        Initialize a role.

        Args:
            context: Shared conversation context
            message_queue: Queue for receiving messages (if None, creates new one)
        """
        self.context = context or ConversationContext()
        self.msg_queue = message_queue or MessageQueue()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._callback: Optional[Callable] = None
        self._history: List[Message] = []
        self._current_action: Optional[Action] = None

    @property
    def is_idle(self) -> bool:
        """Check if this role has no pending messages or actions"""
        return self.msg_queue.is_empty() and self._current_action is None

    def subscribe(self, msg_type: MessageType, sender: str = ""):
        """
        Subscribe to a message type from a specific sender.

        Args:
            msg_type: Type of message to subscribe to
            sender: Specific sender (empty = from anyone)
        """
        self.subscribed_types.add(msg_type)
        if sender:
            self.subscribed_from.add(sender)

    def unsubscribe(self, msg_type: MessageType, sender: str = ""):
        """Unsubscribe from a message type"""
        self.subscribed_types.discard(msg_type)
        if sender:
            self.subscribed_from.discard(sender)

    def receive(self, message: Message) -> bool:
        """
        Receive a message and add it to the inbox.

        Returns:
            True if message was added, False if filtered out
        """
        # Check if we subscribe to this type
        if message.msg_type not in self.subscribed_types:
            # Also check if we subscribe to all types
            if MessageType.REQUIREMENT not in self.subscribed_types:
                return False

        # Check if we subscribe to this sender
        if self.subscribed_from and message.sent_from not in self.subscribed_from:
            return False

        # Add to queue
        result = self.msg_queue.put(message)
        if result:
            self._history.append(message)
            logger.debug(f"[{self.name}] Received: {message.msg_type} from {message.sent_from}")
        return result

    def _filter_messages(self) -> List[Message]:
        """
        Filter messages based on subscriptions.

        Returns:
            List of messages that this role should process
        """
        all_messages = self.msg_queue.get_all()
        filtered = []

        for msg in all_messages:
            if msg.msg_type in self.subscribed_types:
                if not self.subscribed_from or msg.sent_from in self.subscribed_from:
                    filtered.append(msg)

        return filtered

    def peek_message(self) -> Optional[Message]:
        """Peek at the next message without removing it"""
        return self.msg_queue.peek()

    def get_next_message(self) -> Optional[Message]:
        """Get the next message from the inbox"""
        return self.msg_queue.get()

    @abstractmethod
    def _think(self, message: Message) -> bool:
        """
        Decide what action to take based on the message.

        Args:
            message: The message to react to

        Returns:
            True if we should act, False if we should skip
        """
        pass

    @abstractmethod
    async def _act(self, message: Message) -> Optional[Message]:
        """
        Execute the chosen action.

        Args:
            message: The triggering message

        Returns:
            Response message, or None if no response needed
        """
        pass

    async def react(self, message: Optional[Message] = None) -> Optional[Message]:
        """
        Main reaction loop: think -> act

        Args:
            message: Optional message to react to (if None, get from queue)

        Returns:
            Response message if any
        """
        # Get message to react to
        if message is None:
            message = self.get_next_message()

        if message is None:
            return None

        # Think phase
        should_act = self._think(message)
        if not should_act:
            logger.debug(f"[{self.name}] Skipping message: {message.id}")
            return None

        # Act phase
        logger.info(f"[{self.name}] Acting on: {message.msg_type}")
        response = await self._act(message)

        return response

    def start_background(self, callback: Optional[Callable[[Message], None]] = None):
        """
        Start background processing in a separate thread.

        Args:
            callback: Optional callback for each reaction result
        """
        self._running = True
        self._callback = callback

        def run_loop():
            import asyncio
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)

            while self._running:
                try:
                    result = loop.run_until_complete(self.react())
                    if result and self._callback:
                        self._callback(result)
                except Exception as e:
                    logger.error(f"[{self.name}] Error in background loop: {e}")
                import time
                time.sleep(0.1)  # Prevent tight loop

            loop.close()

        self._thread = threading.Thread(target=run_loop, daemon=True)
        self._thread.start()

    def stop_background(self):
        """Stop background processing"""
        self._running = False
        if self._thread:
            self._thread.join(timeout=5)

    def get_history(self) -> List[Message]:
        """Get message history"""
        return self._history.copy()

    def clear_history(self):
        """Clear message history"""
        self._history.clear()

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__}(name={self.name}, profile={self.profile})>"


class CoordinatedRole(Role):
    """
    A role that coordinates with other roles in the team.

    This adds team coordination capabilities like sending messages
    to other roles and tracking team state.
    """

    def __init__(
        self,
        context: Optional[ConversationContext] = None,
        message_queue: Optional[MessageQueue] = None,
        team: Optional["Team"] = None,
    ):
        super().__init__(context, message_queue)
        self.team = team

    def set_team(self, team: "Team"):
        """Set the team this role belongs to"""
        self.team = team

    def send_to(self, role_name: str, message: Message) -> bool:
        """
        Send a message to a specific role.

        Args:
            role_name: Name of the target role
            message: Message to send

        Returns:
            True if sent successfully
        """
        if self.team is None:
            logger.warning(f"[{self.name}] No team set, cannot send message")
            return False

        return self.team.send_message(role_name, message)

    def broadcast(self, message: Message) -> int:
        """
        Broadcast a message to all roles.

        Args:
            message: Message to broadcast

        Returns:
            Number of roles that received the message
        """
        if self.team is None:
            logger.warning(f"[{self.name}] No team set, cannot broadcast")
            return 0

        return self.team.broadcast(message)

    @property
    def team_members(self) -> List[str]:
        """Get list of team member names"""
        if self.team is None:
            return []
        return self.team.get_role_names()
