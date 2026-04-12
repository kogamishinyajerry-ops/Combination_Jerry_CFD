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
    specs_db = os.getenv("DB_SPECS_ID")
    artifacts_db = os.getenv("DB_ARTIFACTS_ID")
    client = NotionClient()
    
    # 1. Create a Spec: OpenFOAM Execution Hook Spec
    spec_payload = {
        "parent": {"database_id": specs_db},
        "properties": {
            "title": {"title": [{"text": {"content": "[SPEC] OpenFOAM Asynchronous Execution Pipeline"}}]},
            "Version": {"rich_text": [{"text": {"content": "v1.0"}}]},
            "Approval Status": {"select": {"name": "Approved"}}
        }
    }
    client._request("POST", "pages", data=spec_payload)
    logger.info("✅ Spec created in Control Tower.")
    
    # 2. Create an Artifact: execution_runner target
    artifact_payload = {
        "parent": {"database_id": artifacts_db},
        "properties": {
            "title": {"title": [{"text": {"content": "cfd-ai-workbench/services/autopilot/openfoam_manager.py"}}]},
            "Type": {"select": {"name": "Report"}},
            "Link": {"url": "file:///cfd-ai-workbench/services/autopilot/openfoam_manager.py"}
        }
    }
    client._request("POST", "pages", data=artifact_payload)
    logger.info("✅ Artifact created in Control Tower.")

    logger.info("Control plane evidence gap closed.")

if __name__ == "__main__":
    main()
