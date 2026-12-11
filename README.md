# Scope Gate

ECE 553 final project: a client with no programming background submits a change, and the team decides whether it still belongs in the current project.

## How to run (zip hand-in)

Unzip the folder and run it on your machine. You do not need GitHub or a hosted cloud app to start the site.

1. Use **Python 3.12**.
2. From the unzipped folder, install dependencies:

```bash
pip install -r requirements.txt
```

3. Put the homework key in the environment. **Do not put secrets in any file in this zip.**

```bash
export API_KEY_MF_AZURE_OPENAI="your-key-here"
```

Blob storage is optional. If `AZURE_STORAGE_CONNECTION_STRING` is unset, the app writes a working copy under `data/working/`. If that variable is set, the same paths are blobs in the container named by `AZURE_STORAGE_CONTAINER` (default `scope-projects`).

4. Start the server with either:

```bash
bash startup.sh
```

or:

```bash
gunicorn --bind=0.0.0.0:8000 app:app
```

5. Open http://localhost:8000

The client page is `/`. The developer page is `/developer`. `GET /health` returns `{"ok": true}`.

Without `API_KEY_MF_AZURE_OPENAI`, a submit shows an error and does not record a decision. Tests do not need the key:

```bash
python3 -m pytest
```

## Project record

Each seed is a folder under `data/projects/`. `equipment-checkout`, `lab-room-booking`, and `staff-directory` each have a `README.md` plus the small project files the model will read. The README holds the original need, progress, due date, buffer, and decision log. There is no separate description object.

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

`scopegate.judge_request(project_id, request_text)` reads that one hand-placed folder and calls the homework Azure OpenAI deployment. Set `API_KEY_MF_AZURE_OPENAI` in the environment first.

`data/labels.json` holds expected outcomes and complexities, written before a scored run. `scopegate/score.py` compares a later draft with those labels. It checks outcome agreement and whether every quote is in that project's pasted files. It does not call the model.

- High complexity moves the completion date.
- Medium complexity moves it when `buffer_days` is below that project’s `small_buffer_days`.
- Low complexity leaves the date where it is.
- A new feature, a changed need, a rejection, or an unclear request does not slide the current date.

Equipment checkout has 10 buffer days, so a medium request stays on the date. Lab room booking has 4, so the same band moves its date.

With `AZURE_STORAGE_CONNECTION_STRING` unset, Reset deletes `data/working/` and recopies the seed folders. When the connection string is set, Reset copies the seed over those blobs and deletes `uploads/` blobs.

## Optional hosted deploy

The zip already runs locally as above. A Linux Python 3.12 Web App can use the same entry point. `runtime.txt` pins `python-3.12`. Prefer `gunicorn --bind=0.0.0.0:8000 --timeout 600 app:app` as the portal startup command. Set application settings by **name only** (`API_KEY_MF_AZURE_OPENAI`, optional `AZURE_STORAGE_CONNECTION_STRING`, optional `AZURE_STORAGE_CONTAINER`). Do not put those values in the zip or the repo. Optional `APP_DEBUG=1` is not a secret; turn it off after debugging. The hosted submit path keeps `client.responses.create` on deployment `ece553fall2026-gpt-6-luna-2026-09-22`.

The proposal deck is `proposal/ECE553_proposal_draft.pptx`.
