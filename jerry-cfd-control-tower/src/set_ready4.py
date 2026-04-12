import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")

phases = client.query_database(db_phases).get("results", [])
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 4: Copilot Action API" in title[0]["plain_text"]:
        client.update_page(p["id"], properties={"Automation State": {"select": {"name": "Autopilot Ready"}}})
        print(f"Set Phase 4 to Ready: {p['id']}")
