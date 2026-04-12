import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")

phases = client.query_database(db_phases).get("results", [])
for p in phases:
    title = p["properties"]["title"]["title"]
    if title:
        text = title[0]["plain_text"]
        status_obj = p["properties"].get("Automation State", {}).get("select", {})
        status_name = status_obj.get("name") if status_obj else ""
        print(f"Phase: {text} | Status: {status_name}")
