"""
ProjectManager Role for OpenClaw

Responsible for:
- Tracking overall project progress across phases
- Coordinating between agents
- Managing the development roadmap
- Reporting status to stakeholders

Following MetaGPT's ProductManager role patterns.
"""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from ..messages import Message, MessageQueue, MessageType, ConversationContext
from .base import Action, CoordinatedRole


logger = logging.getLogger(__name__)


class CreatePhasePlanAction(Action):
    """Create a development phase plan"""

    name = "CreatePhasePlan"
    description = "Create a detailed plan for completing a development phase"

    def __init__(self, phase_name: str, requirements: str, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.phase_name = phase_name
        self.requirements = requirements

    async def run(self) -> Message:
        """Generate a phase plan with tasks and milestones"""
        # Parse requirements and create tasks
        tasks = self._parse_tasks()

        plan_content = f"""# Phase Plan: {self.phase_name}

## Overview
- **Created**: {datetime.now().isoformat()}
- **Phase**: {self.phase_name}
- **Status**: IN PROGRESS

## Tasks
"""

        for i, task in enumerate(tasks, 1):
            plan_content += f"""
### {i}. {task['title']}
**Type**: {task['type']}
**Description**: {task['description']}
**Assigned to**: {task['assigned_to']}
"""

        # Add context about current phase
        if "Phase 5" in self.phase_name:
            plan_content += """
## Phase 5: Testing & QA

### Objective
Create comprehensive test infrastructure for CFD Workbench

### Deliverables
1. pytest configuration (pytest.ini, conftest.py)
2. Unit tests for core/* modules
3. Unit tests for services/* modules
4. Integration tests for API and Docker
5. CI/CD pipeline (GitHub Actions)

### Workflow
1. **Architect** designs test architecture
2. **Coder** generates test files
3. **Evaluator** validates and runs tests
4. **ProjectManager** reviews results

### Quality Targets
- Unit test coverage: 80%
- All tests must pass
- CI pipeline must be green
"""
        elif "Phase 6" in self.phase_name:
            plan_content += """
## Phase 6: Production Deployment

### Objective
Deploy CFD Workbench to production

### Deliverables
1. Docker Compose configuration
2. Environment configuration
3. Health checks
4. Monitoring setup
5. Release process
"""

        return Message.create_message(
            content=plan_content,
            msg_type=MessageType.TASK,
            sent_from="ProjectManager",
            cause_by=self.name,
            instruct_content={
                "phase": self.phase_name,
                "action": "plan_created",
                "timestamp": datetime.now().isoformat(),
                "tasks": tasks,
            },
        )

    def _parse_tasks(self) -> List[Dict[str, str]]:
        """Parse requirements into tasks"""
        tasks = []

        if "Phase 5" in self.phase_name:
            tasks = [
                {
                    "title": "Design test architecture",
                    "type": "architecture",
                    "description": "Design test structure and fixtures",
                    "assigned_to": "Architect",
                },
                {
                    "title": "Generate pytest configuration",
                    "type": "implementation",
                    "description": "Create pytest.ini and conftest.py",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Create unit tests for core modules",
                    "type": "implementation",
                    "description": "Test orchestrator, storage, cache modules",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Create unit tests for services",
                    "type": "implementation",
                    "description": "Test case_planner, foam_generator, runner",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Create integration tests",
                    "type": "implementation",
                    "description": "Test API endpoints and Docker integration",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Set up CI/CD pipeline",
                    "type": "infrastructure",
                    "description": "Configure GitHub Actions workflow",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Validate test suite",
                    "type": "validation",
                    "description": "Run tests and verify coverage",
                    "assigned_to": "Evaluator",
                },
            ]
        else:
            tasks = [
                {
                    "title": "Analyze requirements",
                    "type": "analysis",
                    "description": "Understand and break down requirements",
                    "assigned_to": "ProjectManager",
                },
                {
                    "title": "Design solution",
                    "type": "architecture",
                    "description": "Create technical design",
                    "assigned_to": "Architect",
                },
                {
                    "title": "Implement solution",
                    "type": "implementation",
                    "description": "Write code",
                    "assigned_to": "Coder",
                },
                {
                    "title": "Test solution",
                    "type": "validation",
                    "description": "Verify correctness",
                    "assigned_to": "Evaluator",
                },
            ]

        return tasks


class CheckProgressAction(Action):
    """Check the progress of ongoing tasks"""

    name = "CheckProgress"
    description = "Check current progress and identify blockers"

    async def run(self) -> Message:
        if self.context is None:
            return Message.create_message(
                content="No context available",
                msg_type=MessageType.REPORT,
                sent_from="ProjectManager",
                cause_by=self.name,
            )

        completed = len(self.context.completed_tasks)
        failed = len(self.context.failed_tasks)
        total = len(self.context.tasks)
        pending = total - completed - failed

        progress = {
            "phase": self.context.phase,
            "total_tasks": total,
            "completed": completed,
            "failed": failed,
            "pending": pending,
            "issues": self.context.issues,
            "budget_used": self.context.budget_used,
        }

        status = "✅ COMPLETE" if pending == 0 and total > 0 else "🔄 IN PROGRESS"

        progress_text = f"""# Progress Report: {self.context.phase}

## Status: {status}

## Task Status
- Total Tasks: {total}
- Completed: {completed}
- Failed: {failed}
- Pending: {pending}

## Issues
{chr(10).join(f"- {issue}" for issue in self.context.issues) if self.context.issues else "No issues reported"}

## Budget
- Used: ${self.context.budget_used:.2f}
"""

        return Message.create_message(
            content=progress_text,
            msg_type=MessageType.REPORT,
            sent_from="ProjectManager",
            cause_by=self.name,
            instruct_content=progress,
        )


class ProjectManager(CoordinatedRole):
    """
    Project Manager Agent

    Coordinates the development team and tracks project progress.
    Acts as the central point for phase planning and task distribution.
    """

    name = "ProjectManager"
    profile = "Project Manager"
    goal = "Ensure timely delivery of high-quality CFD Workbench features"
    constraints = (
        "Coordinate with Architect for design decisions. "
        "Ensure Coder has clear requirements. "
        "Review Evaluator feedback and adjust plans accordingly."
    )

    def __init__(self, context: Optional[ConversationContext] = None):
        super().__init__(context)
        self.subscribe(MessageType.REQUIREMENT)
        self.subscribe(MessageType.REPORT)
        self.subscribe(MessageType.REVIEW)
        self.subscribe(MessageType.ERROR)
        self._phase_complete = False

    def _think(self, message: Message) -> bool:
        """Decide whether to act based on the message"""
        # Always act on requirement messages
        if message.msg_type == MessageType.REQUIREMENT:
            return True
        # Act on error reports
        if message.msg_type == MessageType.ERROR:
            logger.warning(f"[ProjectManager] Received error: {message.content}")
            return True
        # Act on progress reports
        if message.msg_type == MessageType.REPORT:
            return True
        # Act on reviews
        if message.msg_type == MessageType.REVIEW:
            return True
        return True

    async def _act(self, message: Message) -> Optional[Message]:
        """Execute the appropriate action"""
        if message.msg_type == MessageType.REQUIREMENT:
            # Parse the requirement and create a phase plan
            self.context.requirement = message.content
            action = CreatePhasePlanAction(
                phase_name=self._extract_phase(message.content),
                requirements=message.content,
                context=self.context,
            )
            response = await action.run()

            # Update context with tasks
            if response.instruct_content and "tasks" in response.instruct_content:
                self.context.tasks = response.instruct_content["tasks"]

            response.send_to = "Architect"  # Send to Architect for design
            return response

        if message.msg_type == MessageType.ERROR:
            # Log error and create corrective action
            self.context.add_issue(f"Error reported: {message.content}")
            action = CheckProgressAction(context=self.context)
            return await action.run()

        if message.msg_type == MessageType.REPORT:
            # Aggregate progress reports
            return self._create_progress_summary(message)

        if message.msg_type == MessageType.REVIEW:
            # Check if this is a validation complete message
            if "Validation" in message.content or "Phase 5" in message.content:
                return self._handle_phase_complete(message)

        return None

    def _handle_phase_complete(self, report_message: Message) -> Optional[Message]:
        """Handle phase completion"""
        logger.info("[ProjectManager] Phase 5 appears complete!")

        self._phase_complete = True

        return Message.create_message(
            content=f"""# 🎉 Phase 5 Complete!

## Summary

**Phase**: {self.context.phase}
**Status**: ✅ COMPLETE

### What was accomplished:

1. **Test Infrastructure Created**
   - pytest.ini - pytest configuration
   - conftest.py - test fixtures and configuration

2. **Unit Tests Generated**
   - tests/unit/core/test_orchestrator.py
   - tests/unit/core/test_storage.py
   - tests/unit/core/test_cache.py
   - tests/unit/services/test_case_planner.py
   - tests/unit/services/test_foam_generator.py
   - tests/unit/services/test_runner.py
   - tests/unit/apps/web/test_paraview_client.py
   - tests/unit/apps/web/test_residual_monitor.py

3. **Integration Tests**
   - tests/integration/test_api.py

4. **CI/CD Pipeline**
   - .github/workflows/ci.yml

### Next Steps:

1. Run the test suite:
   ```bash
   cd ~/Documents/Combination_Jerry_CFD/cfd-ai-workbench
   source ~/.openviking/venv/bin/activate
   pytest tests/ -v
   ```

2. Add more test cases as needed

3. Move to Phase 6: Production Deployment

---

**Team Performance**:
- Rounds: {self.context.round_count}
- Budget: ${self.context.budget_used:.2f}
- Issues: {len(self.context.issues)}
""",
            msg_type=MessageType.REPORT,
            sent_from="ProjectManager",
            cause_by="PhaseComplete",
        )

    def _extract_phase(self, content: str) -> str:
        """Extract phase name from requirement content"""
        if "Phase 5" in content or "Testing" in content or "test" in content.lower():
            return "Phase 5: Testing & QA"
        elif "Phase 6" in content or "Deployment" in content:
            return "Phase 6: Production Deployment"
        elif "Phase 2" in content:
            return "Phase 2: OpenFOAM Deep Integration"
        elif "Phase 3" in content:
            return "Phase 3: Performance & Scalability"
        elif "Phase 4" in content:
            return "Phase 4: User Experience"
        return "Unknown Phase"

    def _create_progress_summary(self, report_msg: Message) -> Message:
        """Create a summary from progress reports"""
        summary = f"""# Progress Summary - {self.context.phase}

## Task Status
- Total Tasks: {len(self.context.tasks)}
- Completed: {len(self.context.completed_tasks)}
- Failed: {len(self.context.failed_tasks)}
- Pending: {len(self.context.tasks) - len(self.context.completed_tasks) - len(self.context.failed_tasks)}

## Issues
{chr(10).join(f"- {issue}" for issue in self.context.issues) if self.context.issues else "No issues reported"}

## Last Report
From: {report_msg.sent_from}
Content: {report_msg.content[:200]}...

## Next Steps
"""

        # Determine next steps based on state
        if self.context.failed_tasks:
            summary += "1. Investigate and fix failed tasks\n"
            summary += "2. Retry failed tests\n"
            summary += "3. Update task assignments\n"
        elif len(self.context.completed_tasks) >= len(self.context.tasks) and len(self.context.tasks) > 0:
            summary += "1. Phase complete - preparing summary\n"
            summary += "2. Move to next phase\n"
        else:
            summary += "1. Continue current phase implementation\n"
            summary += "2. Coder should generate test files\n"
            summary += "3. Evaluator should validate tests\n"

        return Message.create_message(
            content=summary,
            msg_type=MessageType.REPORT,
            sent_from="ProjectManager",
            cause_by="CreateProgressSummary",
            instruct_content={
                "phase": self.context.phase,
                "completed": len(self.context.completed_tasks),
                "total": len(self.context.tasks),
            },
        )

    def create_phase_plan(self, phase_name: str, requirements: str) -> Message:
        """Synchronous method to create a phase plan"""
        action = CreatePhasePlanAction(phase_name, requirements, self.context)
        return action.run()

    def is_phase_complete(self) -> bool:
        """Check if current phase is complete"""
        return self._phase_complete
