import os
import sys
import logging
from dotenv import load_dotenv

sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    logger.info("Initializing V2 Relations Cross-linking...")
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db = os.getenv("DB_PHASES_ID")
    tasks_db = os.getenv("DB_TASKS_ID")
    
    if not phases_db or not tasks_db:
        logger.error("DB IDs missing.")
        return

    client = NotionClient()
    
    # Configure Tasks DB to relate to Phases
    payload = {
        "properties": {
            "Phase Relation": {
                "relation": {
                    "database_id": phases_db,
                    "type": "single_property",
                    "single_property": {}
                }
            }
        }
    }
    
    logger.info("Sending PATCH to Tasks Database to add Phase Relation...")
    try:
        res = client._request("PATCH", f"databases/{tasks_db}", data=payload)
        logger.info("✅ Relation 'Phase Relation' successfully added to Tasks DB.")
    except Exception as e:
        logger.error(f"Failed to add relation: {e}")

if __name__ == "__main__":
    main()
