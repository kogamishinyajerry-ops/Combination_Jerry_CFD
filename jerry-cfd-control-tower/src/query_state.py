import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")
db_tasks = os.environ.get("DB_TASKS_ID")

print("═══ PHASES ═══")
phases = client.query_database(db_phases).get("results", [])
for p in phases:
    title = p["properties"]["title"]["title"]
    if title:
        text = title[0]["plain_text"]
        state = p["properties"].get("Automation State", {}).get("select", {})
        state_name = state.get("name") if state else "N/A"
        print(f"  [{state_name:20s}] {text}")

print("\n═══ PENDING TASKS ═══")
tasks = client.query_database(db_tasks).get("results", [])
for t in tasks:
    title = t["properties"]["title"]["title"]
    if title:
        text = title[0]["plain_text"]
        status = t["properties"].get("Status", {}).get("select", {})
        status_name = status.get("name") if status else "N/A"
        if status_name not in ["Done"]:
            print(f"  [{status_name:15s}] {text[:90]}")
