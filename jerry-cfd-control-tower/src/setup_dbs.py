import os
import argparse
import logging
from dotenv import load_dotenv, set_key
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Bootstrap Notion Control Tower Databases")
    parser.add_argument("--page", required=True, help="Parent Page ID in Notion")
    args = parser.parse_args()

    # Load existing .env if any
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    client = NotionClient()
    parent_id = args.page
    
    logger.info(f"Bootstrapping Notion DBs in page: {parent_id}")

    # We define minimal schemas for the MVP matching the 5-layer architecture.
    databases_schema = {
        "Projects": {
            "title": {"title": {}},
            "Project ID": {"rich_text": {}},
            "Owner": {"people": {}},
            "Project Status": {"select": {
                "options": [{"name": "Active", "color": "green"}, {"name": "Archived", "color": "gray"}]
            }}
        },
        "Phases": {
            "title": {"title": {}},
            "Phase Number": {"number": {}},
            "Current Phase": {"rich_text": {}},
            "Automation State": {"select": {
                "options": [{"name": "Autopilot Ready", "color": "green"}, {"name": "Blocked", "color": "red"}]
            }}
        },
        "Tasks": {
            "title": {"title": {}},
            "Task ID": {"rich_text": {}},
            "Priority": {"select": {
                "options": [{"name": "P0", "color": "red"}, {"name": "P1", "color": "yellow"}]
            }},
            "Status": {"select": {
                "options": [{"name": "Ready", "color": "blue"}, {"name": "In Progress", "color": "yellow"}, {"name": "Done", "color": "green"}]
            }},
            "Acceptance Criteria": {"rich_text": {}}
        },
        "Specs": {
            "title": {"title": {}},
            "Version": {"rich_text": {}},
            "Approval Status": {"select": {
                "options": [{"name": "Approved", "color": "green"}, {"name": "Pending", "color": "yellow"}]
            }}
        },
        "Constraints": {
            "title": {"title": {}},
            "Type": {"select": {
                "options": [{"name": "Boundary", "color": "purple"}, {"name": "Architecture", "color": "blue"}]
            }}
        },
        "Reviews": {
            "title": {"title": {}},
            "Reviewer": {"people": {}},
            "Decision": {"select": {
                "options": [{"name": "Pass", "color": "green"}, {"name": "Blocked", "color": "red"}]
            }}
        },
        "Artifacts": {
            "title": {"title": {}},
            "Link": {"url": {}},
            "Type": {"select": {
                "options": [{"name": "Diagram", "color": "blue"}, {"name": "Report", "color": "yellow"}]
            }}
        }
    }

    # Store created IDs
    db_ids = {}

    for db_name, properties in databases_schema.items():
        logger.info(f"Creating {db_name} database...")
        try:
            result = client.create_database(parent_page_id=parent_id, title=db_name, properties=properties)
            db_id = result["id"]
            db_ids[f"DB_{db_name.upper()}_ID"] = db_id
            logger.info(f"✅ {db_name} created: {db_id}")
        except Exception as e:
            logger.error(f"Failed to create {db_name}: {e}")

    # Write back to .env
    for key, value in db_ids.items():
        set_key(env_path, key, value)
        os.environ[key] = value

    logger.info("Bootstrap complete. .env updated with Database IDs.")
    
    # We purposefully exclude cross-referencing Relation logic here to keep MVP simple,
    # Notion API requires IDs of created DBs to link them via relations, which can be manually added in UI 
    # or enhanced in a future iteration.

if __name__ == "__main__":
    main()
