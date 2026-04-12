"""
Architect Role for OpenClaw

Responsible for:
- Designing system architecture for each phase
- Creating technical specifications
- Defining module interfaces and relationships
- Ensuring architectural consistency

Following MetaGPT's Architect role patterns.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..messages import Message, MessageQueue, MessageType, ConversationContext
from .base import Action, CoordinatedRole


logger = logging.getLogger(__name__)


class DesignArchitectureAction(Action):
    """Design system architecture based on requirements"""

    name = "DesignArchitecture"
    description = "Create system architecture design for a phase"

    def __init__(self, requirements: str, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.requirements = requirements

    async def run(self) -> Message:
        """Generate system architecture specification"""
        if "Phase 5" in self.context.phase:
            spec = self._generate_phase5_spec()
        else:
            spec = self._generate_generic_spec()

        return Message.create_message(
            content=spec,
            msg_type=MessageType.SPEC,
            sent_from="Architect",
            cause_by=self.name,
            instruct_content={
                "phase": self.context.phase if self.context else "Unknown",
                "action": "spec_created",
                "timestamp": datetime.now().isoformat(),
            },
        )

    def _generate_phase5_spec(self) -> str:
        """Generate Phase 5 testing architecture specification"""
        return """# System Architecture Specification: Phase 5 Testing & QA

**Generated**: {datetime.now().isoformat()}
**Phase**: Phase 5: Testing & QA

---

## 1. Overview

Phase 5 establishes comprehensive testing infrastructure for CFD Workbench, ensuring code quality and preventing regressions.

## 2. Test Architecture

### 2.1 Test Pyramid

```
       ┌─────────────┐
       │ Integration │
       │   Tests    │
       ├─────────────┤
       │   Unit      │
       │   Tests     │
       ├─────────────┤
       │   Core      │
       │   Modules   │
       └─────────────┘
```

### 2.2 Test Structure

```
tests/
├── unit/
│   ├── core/
│   │   ├── test_orchestrator.py   # Task queue, workers
│   │   ├── test_storage.py        # Database operations
│   │   └── test_cache.py          # Redis caching
│   ├── services/
│   │   ├── test_case_planner.py   # Case planning
│   │   ├── test_foam_generator.py # Case generation
│   │   └── test_runner.py         # Job execution
│   └── apps/
│       └── web/
│           ├── test_paraview_client.py
│           └── test_residual_monitor.py
├── integration/
│   ├── test_api.py                # REST API
│   └── test_docker_integration.py # Docker adapter
└── conftest.py                     # Shared fixtures
```

### 2.3 Test Configuration

**pytest.ini**:
- testpaths = tests
- python_files = test_*.py
- asyncio_mode = auto (for async tests)
- markers: unit, integration, slow

**conftest.py**:
- mock_context fixture
- mock_docker_client fixture
- mock_redis fixture
- sample_case_config fixture
- temp_case_dir fixture

### 2.4 Test Categories

| Category | Location | Count | Target |
|----------|----------|-------|--------|
| Unit Tests | tests/unit/ | ~40 | 80% coverage |
| Integration | tests/integration/ | ~10 | 60% coverage |
| API Tests | tests/integration/test_api.py | ~15 | 70% coverage |

## 3. CI/CD Pipeline

### 3.1 GitHub Actions Workflow

```yaml
Trigger: push to main/develop, pull_request
Jobs:
  - test: pytest tests/ -v --cov
  - lint: flake8, black, isort
```

### 3.2 Quality Gates

- All unit tests must pass
- Coverage >= 70%
- No flake8 errors
- Black formatting valid

## 4. Implementation Files

| File | Purpose | Priority |
|------|---------|----------|
| pytest.ini | pytest configuration | HIGH |
| conftest.py | Shared test fixtures | HIGH |
| tests/unit/core/*.py | Core module tests | HIGH |
| tests/unit/services/*.py | Service tests | MEDIUM |
| tests/integration/*.py | Integration tests | MEDIUM |
| .github/workflows/ci.yml | CI pipeline | HIGH |

## 5. Dependencies

```txt
pytest>=7.0.0
pytest-asyncio>=0.21.0
pytest-cov>=4.0.0
pytest-mock>=3.10.0
```

## 6. Execution

```bash
# Run all tests
pytest tests/ -v

# Run with coverage
pytest tests/ --cov=.gitignore --cov-report=html

# Run specific category
pytest tests/unit/ -v
pytest tests/integration/ -v -m integration
```

---

*This specification guides Coder to generate test files.*
""".format(datetime=datetime)

    def _generate_generic_spec(self) -> str:
        """Generate generic architecture specification"""
        return f"""# System Architecture Specification

**Generated**: {datetime.now().isoformat()}
**Phase**: {self.context.phase if self.context else "Unknown"}

---

## Overview

{self.requirements[:500]}

---

## Architecture

### High-Level Design
- Modular architecture
- Clear separation of concerns
- API-driven communication

### Module Structure
- core/* - Core infrastructure
- services/* - Business logic
- apps/* - User interfaces

---

*This specification serves as the blueprint for implementation.*
"""


class ReviewArchitectureAction(Action):
    """Review an existing architecture for issues"""

    name = "ReviewArchitecture"
    description = "Review architecture design for improvements"

    async def run(self) -> Message:
        if self.context is None:
            return Message.create_message(
                content="No context available for review",
                msg_type=MessageType.REVIEW,
                sent_from="Architect",
                cause_by=self.name,
            )

        issues = []

        # Check context for architecture issues
        if len(self.context.tasks) > 20:
            issues.append("Too many tasks - consider breaking into smaller phases")

        if not self.context.spec:
            issues.append("No specification found - ensure Architect creates specs before coding")

        if issues:
            review_content = "# Architecture Review\n\n## Issues Found\n" + "\n".join(f"- {i}" for i in issues)
        else:
            review_content = "# Architecture Review\n\n## Status: PASS\n\nNo major issues found in the current architecture."

        return Message.create_message(
            content=review_content,
            msg_type=MessageType.REVIEW,
            sent_from="Architect",
            cause_by=self.name,
        )


class Architect(CoordinatedRole):
    """
    Architect Agent

    Designs system architecture and technical specifications.
    Works with ProjectManager to ensure architectural consistency.
    """

    name = "Architect"
    profile = "Software Architect"
    goal = "Design scalable, maintainable system architecture"
    constraints = (
        "Ensure all components have clear interfaces. "
        "Document architectural decisions. "
        "Consider future extensibility."
    )

    def __init__(self, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.subscribe(MessageType.REQUIREMENT)
        self.subscribe(MessageType.TASK)
        self._spec_created = False

    def _think(self, message: Message) -> bool:
        """Decide whether to act based on the message"""
        # Act on requirement messages
        if message.msg_type == MessageType.REQUIREMENT:
            return True
        # Act on task messages that need architectural input
        if message.msg_type == MessageType.TASK:
            if "design" in message.content.lower() or "architecture" in message.content.lower():
                return True
        return False

    async def _act(self, message: Message) -> Optional[Message]:
        """Execute the appropriate action"""
        if message.msg_type == MessageType.REQUIREMENT:
            # Design architecture based on requirements
            self.context.requirement = message.content
            action = DesignArchitectureAction(
                requirements=message.content,
                context=self.context,
            )
            response = await action.run()
            self.context.spec = response.content
            self._spec_created = True

            logger.info("[Architect] Created architecture specification")
            response.send_to = "Coder"  # Send to Coder for implementation
            return response

        if message.msg_type == MessageType.TASK:
            # Review architecture if needed
            action = ReviewArchitectureAction(context=self.context)
            return await action.run()

        return None

    def create_spec(self, requirements: str) -> Message:
        """Synchronous method to create architecture specification"""
        self.context.requirement = requirements
        action = DesignArchitectureAction(requirements=requirements, context=self.context)
        return action.run()

    def is_spec_created(self) -> bool:
        """Check if specification was created"""
        return self._spec_created
