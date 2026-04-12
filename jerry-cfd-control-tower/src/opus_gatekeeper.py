import os
import sys
import logging
from dotenv import load_dotenv

sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def generate_opus_pack():
    """Simulate assembling diffs, walkthroughs into an Opus Review Pack"""
    pack_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), "OPUS_REVIEW_PACK.md")
    with open(pack_path, "w", encoding="utf-8") as f:
        f.write("# OPUS 4.6 REVIEW PACK\n\n")
        f.write("> ⚠️ **ATTENTION OPUS 4.6**: The Agent has paused execution.\n")
        f.write("A formal Repo Verification Mirror has been submitted to resolve the governance blockers and request OpenFOAM runtime Open Authority.\n\n")
        f.write("[Reference RVM](file:///Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/RVM_CFD_SubPhase1_Authority.md)\n")
    return pack_path

def main():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db_id = os.getenv("DB_PHASES_ID")
    tasks_db_id = os.getenv("DB_TASKS_ID")
    if not phases_db_id or not tasks_db_id:
        logger.error("DB IDs missing.")
        return

    client = NotionClient()

    # Read context to know what we were doing
    ctx_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".notion_context.md")
    task_id = None
    phase_id = None
    
    if os.path.exists(ctx_file):
        with open(ctx_file, "r", encoding="utf-8") as f:
            for line in f:
                if line.startswith("- **Task ID:**"):
                    task_id = line.replace("- **Task ID:**", "").strip()
                if line.startswith("- **Phase ID:**"):
                    phase_id = line.replace("- **Phase ID:**", "").strip()

    if task_id:
        # Mark Task as Done
        client.update_page(task_id, properties={"Status": {"select": {"name": "Done"}}})
        logger.info(f"Task {task_id} marked as Done.")

    if phase_id:
        # Block Phase pending Opus 4.6
        client.update_page(phase_id, properties={"Automation State": {"select": {"name": "Blocked"}}})
        logger.info(f"Phase {phase_id} Automation State marked as 'Blocked'.")
        
        # We could also create an entry in the "Reviews" database here linked to the Phase
        # reviews_db_id = os.getenv("DB_REVIEWS_ID")
        # client("POST", "pages", data={"parent": {"database_id": reviews_db_id}, "properties": {"Decision": "Pending", "Phase":...}})

    # Generate the physical review pack
    pack_path = generate_opus_pack()
    
    logger.info("🛑 SYNCHRONOUS PAUSE 🛑")
    logger.info(f"Execution suspended. Opus Review Pack generated at: {pack_path}")
    logger.info("Agent is grounded. Waiting for Chief Reviewer / Opus 4.6 approval in Notion.")

if __name__ == "__main__":
    main()
