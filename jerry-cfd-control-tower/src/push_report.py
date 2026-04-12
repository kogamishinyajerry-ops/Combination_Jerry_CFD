import os
import argparse
import logging
from dotenv import load_dotenv
from notion_client import NotionClient

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description="Push Execution Report to Notion")
    parser.add_argument("--phase_id", required=False, help="Notion Phase Page ID to update")
    parser.add_argument("--report_path", required=False, help="Path to local walkthrough.md or summary")
    args = parser.parse_args()

    env_path = os.path.join(os.path.dirname(__file__), ".env")
    load_dotenv(env_path)
    
    phases_db_id = os.getenv("DB_PHASES_ID")
    if not phases_db_id:
        logger.error("DB_PHASES_ID not found in .env. Configuration incomplete.")
        return

    client = NotionClient()

    phase_id = args.phase_id
    if not phase_id:
        # Fallback to reading the .notion_context.md if Phase ID isn't provided
        ctx_file = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), ".notion_context.md")
        if os.path.exists(ctx_file):
            with open(ctx_file, "r") as f:
                for line in f:
                    if line.startswith("Notion Page ID:"):
                        phase_id = line.split(":")[1].strip()
                        break
                        
    if not phase_id:
        logger.error("Could not determine phase_id to update.")
        return
        
    logger.info(f"Targeting Phase ID: {phase_id}")
    
    # 1. Update Phase Status to Blocked or equivalent pending review
    # We update the "Automation State" to "Blocked" to signal completion back to the Control Tower.
    try:
        client.update_page(phase_id, properties={
            "Automation State": {
                "select": {"name": "Blocked"}
            }
        })
        logger.info("Automation State updated to 'Blocked' (Awaiting Review).")
    except Exception as e:
        logger.warning(f"Could not update Phase state: {e}")

    # 2. Append Walkthrough Report as children blocks to the Phase (or Task)
    report_path = args.report_path
    if not report_path:
        # Look for the internal brain walkthrough
        # The true location depends on app data dir... assuming a local dummy or user provided path.
        logger.info("No report path provided. Skipping content upload.")
        return
        
    if os.path.exists(report_path):
        with open(report_path, "r", encoding="utf-8") as f:
            content = f.read()[:2000] # Cap text size as Notion block limits apply
            
        # Push to Notion as a paragraph block
        # In a robust implementation, this would chunk the markdown and convert to Notion blocks.
        children_blocks = [
            {
                "object": "block",
                "type": "paragraph",
                "paragraph": {
                    "rich_text": [{"type": "text", "text": {"content": content}}]
                }
            }
        ]
        
        try:
            client.append_blocks(phase_id, children=children_blocks)
            logger.info("Appended summary to Notion Phase.")
        except Exception as e:
            logger.error(f"Failed to append blocks: {e}")

if __name__ == "__main__":
    main()
