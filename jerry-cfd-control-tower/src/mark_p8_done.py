import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_tasks = os.environ.get("DB_TASKS_ID")
db_phases = os.environ.get("DB_PHASES_ID")

tasks = client.query_database(db_tasks).get("results", [])
for t in tasks:
    title = t["properties"]["title"]["title"]
    if not title:
        continue
    text = title[0]["plain_text"]
    status = t["properties"].get("Status", {}).get("select", {})
    status_name = status.get("name") if status else ""
    if status_name not in ["Done"] and ("auto-report" in text.lower() or "auto report" in text.lower() or "teach" in text.lower() or "draft" in text.lower() or "gate results" in text.lower() or "report" in text.lower()):
        client.update_page(t["id"], properties={"Status": {"select": {"name": "Done"}}})
        print(f"  ✅ {text[:80]}")

phases = client.query_database(db_phases).get("results", [])
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 8" in title[0]["plain_text"]:
        client.update_page(p["id"], properties={"Automation State": {"select": {"name": "Blocked"}}})
        print(f"  🔒 Phase 8 completed and locked")
        
print("\n🛑 SYNCHRONOUS PAUSE 🛑\nAgent is grounded.")
