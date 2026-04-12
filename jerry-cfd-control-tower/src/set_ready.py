import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")

phases = client.query_database(db_phases)
for p in phases.get("results", []):
    title = p["properties"]["title"]["title"][0]["plain_text"]
    if "Phase 3" in title:
        client.update_page(p["id"], properties={"Automation State": {"select": {"name": "Autopilot Ready"}}})
        print(f"Set Phase 3 to Ready: {p['id']}")
