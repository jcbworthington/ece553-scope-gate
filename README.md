# ECE 553 final project proposal

First draft of the three-slide proposal: a client with no programming background submits a change, and the team decides whether it still belongs in the current project.

The deck is `proposal/ECE553_proposal_draft.pptx`. Speaker notes are on each slide. To regenerate it after editing the layout:

```bash
python3 proposal/build_slides.py
```

## Project record

Each seed is a folder under `data/projects/`. `equipment-checkout` and `lab-room-booking` each have a `README.md` plus the small project files the model will read. The README holds the original need, progress, due date, buffer, and decision log. There is no separate description object.

A later prompt pastes the folder with `Project.prompt_text()`. README comes first. Every other file follows in path order. Each block is the path, then the file text:

```text
----- README.md -----
# Equipment checkout
...

----- app/reminders.py -----
"""One email reminder before a reservation."""
...
```

The date rule lives in `scopegate/model.py` and does not call a model. It uses `buffer_days` and `small_buffer_days` from that project's README.

`scopegate.judge_request(project_id, request_text)` reads that one hand-placed folder and calls the homework Azure OpenAI deployment. Set `API_KEY_MF_AZURE_OPENAI` in the environment first. The tests do not call the network and pass when the key is unset.

`data/labels.json` holds eleven expected outcomes and complexities, written before any scored run. `scopegate/score.py` compares a later draft with those labels. It checks outcome agreement and whether every quote is in that project's pasted files. It does not call the model. The live score is still waiting on `API_KEY_MF_AZURE_OPENAI`.

- High complexity moves the completion date.
- Medium complexity moves it when `buffer_days` is below that project’s `small_buffer_days`.
- Low complexity leaves the date where it is.
- A new feature or a changed need does not slide the current date.

Equipment checkout has 10 buffer days, so a medium request stays on the date. Lab room booking has 4, so the same band moves its date.

```bash
pip install -r requirements.txt
python3 -m pytest
python3 -m flask --app scopegate.web:create_app run --port 5055
```

The client page is `/` and the developer page is `/developer`. With `AZURE_STORAGE_CONNECTION_STRING` unset, decisions are written under `data/working/`, a copy of the hand-placed folders. Reset deletes that copy and recopies the folders. When the connection string is set, the same paths are blobs in the container named by `AZURE_STORAGE_CONTAINER` (default `scope-projects`). Place those folders in the container by hand. Reset copies the seed over those blobs and deletes `uploads/` blobs. Do not commit the connection string. Set `API_KEY_MF_AZURE_OPENAI` before a real submit. Without it, the page shows the error and does not record a decision.

## Azure App Service

The site is not deployed from this repo. Create a Linux Python Web App in the portal, then enter these settings. Do not put the values in the repo.

- Stack: Python 3.12. `runtime.txt` pins `python-3.12`.
- Startup Command: `bash startup.sh` (set in the Azure portal; the GitHub Actions deploy cannot set it with publish-profile auth).
- That script `cd`s to the repo root, then runs `python -m gunicorn --chdir <root> --bind=0.0.0.0:${PORT:-${WEBSITES_PORT:-8000}} --timeout 600 "scopegate.web:create_app()"`.
- `GET /health` returns `{"ok": true}` without copying working folders or importing Azure/OpenAI. Use it to tell a failed process start from a page-load error.
- Optional application setting `APP_DEBUG=1` (not a secret): unhandled 500s return the exception text as plain text, with connection strings and API keys redacted. Turn it off after debugging.
- Application settings, names only:
  - `API_KEY_MF_AZURE_OPENAI`
  - `AZURE_STORAGE_CONNECTION_STRING`
- Optional application setting: `AZURE_STORAGE_CONTAINER` if the container is not `scope-projects`.
- Place the mock project folders in that container by hand before the first request.
- The hosted submit path keeps `client.responses.create` on deployment `ece553fall2026-gpt-6-luna-2026-09-22`. Do not create a new deployment.
