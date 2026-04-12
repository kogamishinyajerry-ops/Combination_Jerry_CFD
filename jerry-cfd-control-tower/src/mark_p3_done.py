import os
import sys
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")
db_tasks = os.environ.get("DB_TASKS_ID")

# Find Phase 3
phases = client.query_database(db_phases).get("results", [])
p3_id = None
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 3: Analogical Reasoning Integration" in title[0]["plain_text"]:
        p3_id = p["id"]
        # Mark phase as Blocked
        client.update_page(p3_id, properties={"Automation State": {"select": {"name": "Blocked"}}})
        print(f"Blocked Phase 3: {p3_id}")

if p3_id:
    tasks = client.query_database(db_tasks).get("results", [])
    for t in tasks:
        # Mark all tasks linked to this phase as Done
        # Assuming we don't have back-relation checking implemented in Python client, we just search by name
        title = t["properties"]["title"]["title"]
        if title:
            text = title[0]["plain_text"]
            if "SimilarityEngine to the Business Graph" in text or "Inject 3 core Golden" in text or "Verify the Business Logic" in text:
                client.update_page(t["id"], properties={"Status": {"select": {"name": "Done"}}})
                print(f"Marked Task as Done: {text}")

import subprocess
with open("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/OPUS_REVIEW_PACK.md", "w") as f:
    f.write("# OPUS 4.6 REVIEW PACK\n\n> ⚠️ **ATTENTION OPUS 4.6**: The Agent has paused execution.\n")
    f.write("All Phase 3 Tasks Completed. Formal architecture review for business logic integration requested.\n")
print("🛑 SYNCHRONOUS PAUSE 🛑")
print("Agent is grounded.")
