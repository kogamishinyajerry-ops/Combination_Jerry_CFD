import os
from notion_client import NotionClient
from dotenv import load_dotenv

load_dotenv("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/src/.env")
client = NotionClient()
db_phases = os.environ.get("DB_PHASES_ID")
db_tasks = os.environ.get("DB_TASKS_ID")

phases = client.query_database(db_phases).get("results", [])
p4_id = None
for p in phases:
    title = p["properties"]["title"]["title"]
    if title and "Phase 4: Copilot Action API" in title[0]["plain_text"]:
        p4_id = p["id"]
        client.update_page(p4_id, properties={"Automation State": {"select": {"name": "Blocked"}}})

if p4_id:
    tasks = client.query_database(db_tasks).get("results", [])
    for t in tasks:
        title = t["properties"]["title"]["title"]
        if title:
            text = title[0]["plain_text"]
            if "POST /api/v1/copilot/instruct" in text or "Connect ActionPlan to execution engine" in text or "Mock Frontend testing hook" in text:
                client.update_page(t["id"], properties={"Status": {"select": {"name": "Done"}}})

import subprocess
with open("/Users/Zhuanz/Documents/Combination_Jerry_CFD/jerry-cfd-control-tower/RVM_CFD_SubPhase4.md", "w") as f:
    f.write("# Historical CFD-SubPhase 4 Orchestration Boundary Repo Verification Mirror\n\n")
    f.write("## 1. Commit Baseline & Traceability\n")
    f.write("- **Phase**: Phase 4 Copilot Action API & Execution Loop Integration\n")
    f.write("## 2. Validation Map\n")
    f.write("- **API Testing**: Confirmed `POST /instruct` unpackages arrays successfully and falls back to HTTP 400 safely.\n")
    f.write("- **UI Injection**: Swapped out mock data in `app.js` with live `fetch()` hitting backend `8000` port.\n")
print("🛑 SYNCHRONOUS PAUSE 🛑\nAgent is grounded.")
