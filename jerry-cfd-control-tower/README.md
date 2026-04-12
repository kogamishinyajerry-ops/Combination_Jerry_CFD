# Jerry CFD Control Tower (AI-Harness v2)

This is the independent Notion Artificial Intelligence Harness Control Tower for the `Combination_Jerry_CFD` workspace. 
It operates under the **AI-Harness v2 Architecture**, leveraging GSD auto-planning, full automation loops, and strict Opus 4.6 review gating.

## High-Level V2 Architecture
1. **SSOT (Single Source of Truth):** 7 core databases in Notion (Projects, Phases, Tasks, Specs, Constraints, Reviews, Artifacts).
2. **Auto-Planning:** Converts `.md` GSD docs into strict database entities.
3. **Continuous Execution:** Worker runs continuously pulling Ready tasks for the active Agent.
4. **Implementation Gating:** Execution triggers a mandatory stop and dumps a review pack for Opus 4.6, awaiting external authorization to unlock the next phase.

## Structure

```
src/
├── .env              # Automatically populated
├── notion_client.py  # Wrapper for Notion API
├── setup_dbs.py      # Bootstraps the 7 canonical Notion databases
├── gsd_planner.py    # Reads GSD.md -> auto-creates Phases and Tasks in Notion
├── auto_worker.py    # Fetches active Context and injects into Agent's local scope
├── opus_gatekeeper.py# Halts run, packages logs into OPUS_REVIEW_PACK.md, sets ReviewHold
└── push_report.py    # Ships telemetry and Walkthroughs upstream to Notion
```

## Bootstrap Instructions

1. Obtain your `Notion API Key` and `GitHub Token` and add them to a `.env` file.
2. In Notion, create a new blank parent page: `Combination CFD Control Tower` and share it to your Integration bot.
3. Retrieve the Page ID.
4. Run setup: `python src/setup_dbs.py --page <YOUR_PAGE_ID>`

 *(Note: Your setup was already successfully executed by the Agent using `install_to_notion.py` in the previous session!)*

## Operations Manual

**Step 1: Plan Phase**
Run `python src/gsd_planner.py /path/to/GSD.md`. The Control Tower databases will populate automatically.

**Step 2: Auto-Develop Loop**
Agent or human runs `python src/auto_worker.py` to pick up the very next available task in the active Phase.

**Step 3: Verification & Gatekeeping**
Once the Phase code is done, the Agent automatically calls `python src/opus_gatekeeper.py`. Execution stops, Notion state updates to `Blocked`, and Opus 4.6 handles the manual review.
