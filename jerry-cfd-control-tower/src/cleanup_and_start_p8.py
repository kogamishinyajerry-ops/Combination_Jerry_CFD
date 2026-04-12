import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")
db_tasks = os.environ.get("DB_TASKS_ID")

# Mark Phase 6 pending tasks as Done (we already implemented them in Phase 6+7)
tasks = client.query_database(db_tasks).get("results", [])
for t in tasks:
    title = t["properties"]["title"]["title"]
    if not title:
        continue
    text = title[0]["plain_text"]
    status = t["properties"].get("Status", {}).get("select", {})
    status_name = status.get("name") if status else ""
    
    if status_name in ["Ready", "In Progress"]:
        if any(kw in text for kw in ["Postprocess Bridge", "Live Diagnostics", "AutopilotRunner", "NLP Pipeline", "LLMParser"]):
            client.update_page(t["id"], properties={"Status": {"select": {"name": "Done"}}})
            print(f"  ✅ Marked Done: {text[:70]}")

# Set Phase 8 to Autopilot Ready
phases = client.query_database(db_phases).get("results", [])
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 8" in title[0]["plain_text"]:
        client.update_page(p["id"], properties={"Automation State": {"select": {"name": "Autopilot Ready"}}})
        print(f"  🚀 Phase 8 set to Autopilot Ready")

# Block completed phases
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 6" in title[0]["plain_text"]:
        client.update_page(p["id"], properties={"Automation State": {"select": {"name": "Blocked"}}})
        print(f"  🔒 Phase 6 set to Blocked (completed)")
