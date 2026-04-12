import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_tasks = os.environ.get("DB_TASKS_ID")

tasks = client.query_database(db_tasks).get("results", [])
for t in tasks:
    title = t["properties"]["title"]["title"]
    if title:
        text = title[0]["plain_text"]
        status_obj = t["properties"].get("Status", {}).get("select", {})
        status_name = status_obj.get("name") if status_obj else ""
        
        if status_name in ["Ready", "In Progress"] and "Chrona" in text:
             client._request("PATCH", f"pages/{t['id']}", data={"archived": True})
             print(f"Archived rogue typo task: {text}")
