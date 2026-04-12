import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_tasks = os.environ.get("DB_TASKS_ID")
db_phases = os.environ.get("DB_PHASES_ID")

payload = {
    "properties": {
        "Phase": {
            "relation": {
                "database_id": db_phases
            }
        }
    }
}
print(client._request("PATCH", f"databases/{db_tasks}", data=payload))
