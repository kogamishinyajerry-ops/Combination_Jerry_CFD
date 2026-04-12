import os
import sys
import logging
from dotenv import load_dotenv

sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    """
    Automated Development Engine.
    Fetches the highest priority Task in "Ready" status from the "Autopilot Ready" Phase,
    and sets up the current context for the AI Agent.
    """
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db_id = os.getenv("DB_PHASES_ID")
    tasks_db_id = os.getenv("DB_TASKS_ID")
    if not phases_db_id or not tasks_db_id:
        logger.error("DB IDs not found. Configure .env properly.")
        return

    client = NotionClient()

    # Find the Autopilot Ready Phase
    phase_filter = {"property": "Automation State", "select": {"equals": "Autopilot Ready"}}
    phases_res = client.query_database(phases_db_id, filter_dict=phase_filter)
    
    if not phases_res.get("results"):
        logger.info("No Phase is marked as 'Autopilot Ready'. Execution paused.")
        return
        
    active_phase = phases_res["results"][0]
    
    # Ideally, we filter Tasks by relation to this Phase, but simplified MVP here queries all Ready Tasks
    task_filter = {"property": "Status", "select": {"equals": "Ready"}}
    tasks_res = client.query_database(tasks_db_id, filter_dict=task_filter)
    
    if not tasks_res.get("results"):
        logger.info("No 'Ready' tasks found for this Phase. It might be time for Opus 4.6 Review.")
        return
        
    # Get the first Ready task
    ready_task = tasks_res["results"][0]
    task_id = ready_task["id"]
    try:
        task_title = ready_task["properties"]["title"]["title"][0]["plain_text"]
    except Exception:
        task_title = "Unnamed Task"
        
    try:
        task_ac = ready_task["properties"]["Acceptance Criteria"]["rich_text"][0]["plain_text"]
    except Exception:
        task_ac = "No details provided."

    logger.info(f"Picked up Task: {task_title}")
    
    # Update Status to "In Progress"
    client.update_page(task_id, properties={"Status": {"select": {"name": "In Progress"}}})
    
    # Write to Agent Context
    # Put context at the local project root
    output_path = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".notion_context.md")
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(f"# AUTOMATED TASK RUN: {task_title}\n\n")
        f.write("## Auto-Generated Context from Notion\n")
        f.write(f"- **Task ID:** {task_id}\n")
        f.write(f"- **Phase ID:** {active_phase['id']}\n")
        f.write(f"- **Acceptance Criteria:**\n{task_ac}\n\n")
        f.write("> Agent Directive: Complete the implementation of this task, then run `python <ControlTower>/src/opus_gatekeeper.py` to trigger the gate.\n")
        
    logger.info(f"Target locked. Context written to {output_path}.")
    logger.info("Agent is clear to engage.")

if __name__ == "__main__":
    main()
