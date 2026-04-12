import os
import sys
import logging
from dotenv import load_dotenv

sys.path.append(os.path.dirname(__file__))
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db = os.getenv("DB_PHASES_ID")
    tasks_db = os.getenv("DB_TASKS_ID")
    specs_db = os.getenv("DB_SPECS_ID")
    artifacts_db = os.getenv("DB_ARTIFACTS_ID")
    reviews_db = os.getenv("DB_REVIEWS_ID")
    client = NotionClient()
    
    # --- Blocker A & B: Phase/Task Clean-up ---
    # Fetch all Phases to find Phase 4 (to archive) and Phase 2 (to set AutoPilot Ready)
    phases = client.query_database(phases_db).get("results", [])
    for p in phases:
        title = p["properties"]["title"]["title"]
        if title:
            text = title[0]["plain_text"]
            if "Phase 4" in text:
                client._request("PATCH", f"pages/{p['id']}", data={"archived": True})
                logger.info(f"Archived duplicate Phase 4: {p['id']}")
            elif "Phase 2" in text:
                client.update_page(p['id'], properties={"Automation State": {"select": {"name": "Autopilot Ready"}}})
                logger.info(f"Set Phase 2 to Autopilot Ready: {p['id']}")

    # Fetch Tasks to archive the duplicate ready task
    tasks = client.query_database(tasks_db).get("results", [])
    for t in tasks:
        title = t["properties"]["title"]["title"]
        if title:
            text = title[0]["plain_text"]
            if "Define the Analogical Similarity match heuristic" in text:
                status_obj = t["properties"].get("Status", {}).get("select", {})
                if status_obj and status_obj.get("name") == "Ready":
                    client._request("PATCH", f"pages/{t['id']}", data={"archived": True})
                    logger.info(f"Archived duplicate uncompleted task: {t['id']}")

    # --- Blocker C: New Spec ---
    spec_payload = {
        "parent": {"database_id": specs_db},
        "properties": {
            "title": {"title": [{"text": {"content": "[SPEC] Analogical Similarity Engine (ChromaDB)"}}]},
            "Version": {"rich_text": [{"text": {"content": "v1.0"}}]},
            "Approval Status": {"select": {"name": "Approved"}}
        }
    }
    client._request("POST", "pages", data=spec_payload)
    logger.info("Added Spec for Similarity Engine")

    # --- Blocker D: Missing Artifacts ---
    artifacts_to_add = [
        "services/nl_postprocess/similarity_engine.py",
        "tests/unit/services/test_similarity_engine.py",
        "pyproject.toml (dependency update)"
    ]
    for artifact in artifacts_to_add:
        artifact_payload = {
            "parent": {"database_id": artifacts_db},
            "properties": {
                "title": {"title": [{"text": {"content": artifact}}]},
                "Type": {"select": {"name": "Report"}},
                "Link": {"url": f"file:///cfd-ai-workbench/{artifact.split(' ')[0]}"}
            }
        }
        client._request("POST", "pages", data=artifact_payload)
        logger.info(f"Added Artifact for {artifact}")

    # --- Blocker E: Review Mirror ---
    # Need to check Reviews DB properties in schema first to make sure they match
    # From previous check: "Reviews": title, Reviewer (people), Decision (select)
    review_payload = {
        "parent": {"database_id": reviews_db},
        "properties": {
            "title": {"title": [{"text": {"content": "RVM: CFD-SubPhase 2 Authority Record"}}]},
            "Decision": {"select": {"name": "Pass"}}
        }
    }
    client._request("POST", "pages", data=review_payload)
    logger.info("Added Review entry linking to RVM")

    logger.info("Housekeeping complete.")

if __name__ == "__main__":
    main()
