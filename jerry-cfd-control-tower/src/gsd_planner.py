import os
import sys
import logging
from dotenv import load_dotenv

# Add src to path if needed
sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def parse_gsd(file_path):
    """
    Very simple parser to extract Phases and Tasks from a GSD.md file.
    Expects format:
    # Phase X: Title
    - [ ] Task Title: Details...
    - [ ] Task Title: Details...
    """
    phases = []
    current_phase = None
    
    with open(file_path, "r", encoding="utf-8") as f:
        for line in f:
            if line.startswith("# Phase"):
                if current_phase:
                    phases.append(current_phase)
                current_phase = {"title": line.strip("# \n"), "tasks": []}
            elif current_phase and line.strip().startswith("- [ ]") or line.strip().startswith("- [x]"):
                task_content = line.strip()[5:].strip()
                current_phase["tasks"].append(task_content)
                
    if current_phase:
        phases.append(current_phase)
        
    return phases

def main():
    if len(sys.argv) < 2:
        print("Usage: python gsd_planner.py <path_to_GSD.md>")
        sys.exit(1)
        
    gsd_file = sys.argv[1]
    
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db = os.getenv("DB_PHASES_ID")
    tasks_db = os.getenv("DB_TASKS_ID")
    
    if not phases_db or not tasks_db:
        logger.error("Database IDs missing from .env. Run setup_dbs.py first.")
        sys.exit(1)
        
    client = NotionClient()
    logger.info(f"Parsing GSD file: {gsd_file}")
    phases = parse_gsd(gsd_file)
    
    for pdx, phase in enumerate(phases):
        logger.info(f"Creating Phase: {phase['title']}")
        # 1. Create Phase
        p_props = {
            "title": {"title": [{"text": {"content": phase["title"]}}]},
            "Automation State": {"select": {"name": "Blocked"}}, # Default blocked until manually readied
            "Phase Number": {"number": pdx + 1}
        }
        # We need a proper client wrapper for general POST pages, let's inject a safe call
        
        # We need a proper client wrapper for general POST pages, let's inject a safe call
        phase_payload = {
            "parent": {"database_id": phases_db},
            "properties": p_props
        }
        phase_result = client._request("POST", "pages", data=phase_payload)
        phase_id = phase_result["id"]
        
        # 2. Create Tasks for this Phase
        for tdx, task in enumerate(phase["tasks"]):
            logger.info(f"  -> Creating Task: {task}")
            t_props = {
                "title": {"title": [{"text": {"content": task.split(":")[0]}}]},
                "Acceptance Criteria": {"rich_text": [{"text": {"content": task}}]},
                "Status": {"select": {"name": "Ready"}},
                "Priority": {"select": {"name": "P1"}},
                "Phase Relation": {"relation": [{"id": phase_id}]}
            }
            task_payload = {
                "parent": {"database_id": tasks_db},
                "properties": t_props
            }
            client._request("POST", "pages", data=task_payload)
            
    logger.info("🎉 GSD Breakdown mapped to Notion Control Tower successfully!")

if __name__ == "__main__":
    main()
