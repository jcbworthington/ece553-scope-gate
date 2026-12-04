---
name: Scope gate today
overview: Finish the scope gate in one day on top of the folder loader and date rule from commit e81dbd6. Mock project folders are placed by hand, and each README already records that project's partial progress. The client dropdown selects one available folder, and that selection is the folder the API reads. Call the homework Azure OpenAI deployment, score it against labels written beforehand, serve the pages with Flask, then move the working files to Blob Storage and the pages to App Service. The app does not create projects.
todos:
  - id: prompt-call
    content: "Add the prompt function. The caller passes the selected project folder. Paste Project.prompt_text() for that folder only (every file, README first, including the partial progress already written there) into one user message, using the homework client AzureOpenAI and client.responses.create, deployment ece553fall2026-gpt-6-luna-2026-09-22, api_version 2025-03-01-preview, and the endpoint from hw6. Read the key from API_KEY_MF_AZURE_OPENAI. Parse JSON for outcome (same_need, new_feature, need_changed), complexity (low, medium, high), quotes, and reason. Apply the existing date rule. Do not let the model invent a due date. A quote that is not in the pasted folder is invalid. No key in the repo. Do not add a seeder."
    status: completed
  - id: labeled-requests
    content: "Labels are written in data/labels.json before any scored run. Eleven rows cover both hand-placed folders, including the reminder item-name request, a wish list, selling the equipment, and that same reminder sentence with a different expected outcome on lab room booking. scopegate/score.py scores outcome agreement and whether every quote is in that project's pasted files, and it does not call the model. The live score through deployment ece553fall2026-gpt-6-luna-2026-09-22 is still waiting on API_KEY_MF_AZURE_OPENAI."
    status: completed
  - id: local-flask
    content: "Flask pages over the hand-placed folders in data/projects. The client dropdown lists those available projects and nothing else. The selected id is what the API uses to read that specific folder. Client page also has a text box, a plain-text file upload, and request status (received, in review, decided). Submit calls the prompt function and deployment ece553fall2026-gpt-6-luna-2026-09-22 for the selected folder. Developer page shows the draft, the quotes, the band, and the date-rule result, then accept or override. Append the decision to that project's README only. The client sees only the plain decision sentence and the note. Reset restores the hand-placed files already in the repo. No seeder, no uploader, no admin flow that creates projects, no accounts, no PDF, no chat box."
    status: completed
  - id: blob-storage
    content: "Point the same dropdown at Azure Blob Storage once Jacob has created the storage account and container and has placed the mock project folders there by hand. One blob per file, paths matching the folders. The selected project id is the prefix the API reads. The app does not upload or create projects. Reset restores those hand-placed blobs. If the storage connection string is unset, read the local hand-placed folders instead. Do not commit the connection string."
    status: completed
  - id: app-service
    content: "The repo is ready for a Linux Python 3.12 Web App. Startup command is bash startup.sh, which runs gunicorn on scopegate.web:create_app(). App settings to enter in the portal, with no values in the repo: API_KEY_MF_AZURE_OPENAI and AZURE_STORAGE_CONNECTION_STRING. The hosted path keeps client.responses.create on deployment ece553fall2026-gpt-6-luna-2026-09-22. The site is not hosted yet, so this stays pending until it is live."
    status: pending
---

# Scope gate today

The loader and the date rule already pass in commit e81dbd6. Today adds the model call, the score, the two pages, and Azure hosting. Do not rebuild the date rule.

Equipment checkout and lab room booking are mock projects, already partially completed. That partial progress lives in each project's README, along with the original need, due date, buffer, and decision log. Jacob places those folders by hand. Placement is not part of the app. Do not add a seeder, an uploader, or an admin flow that creates projects.

The client dropdown lists the projects that are already available. The selected project is the only folder the API reads for that request.

## What Jacob provides

Set these in the environment. Do not paste them into chat and do not commit them.

- `API_KEY_MF_AZURE_OPENAI` before the prompt call. The homework Azure OpenAI resource already exists. Do not create a new deployment. The code uses `ece553fall2026-gpt-6-luna-2026-09-22`, `api_version` `2025-03-01-preview`, and the endpoint from `hw6_prompting.ipynb`.
- A Storage account and one blob container, created in the Azure portal, before the Blob Storage step. Place the mock project folders into that container by hand. Put the connection string in the environment as `AZURE_STORAGE_CONNECTION_STRING`.
- An App Service plan and a Linux Python Web App, created in the Azure portal, before the last step. In that Web App's application settings, set `API_KEY_MF_AZURE_OPENAI` and `AZURE_STORAGE_CONNECTION_STRING`.

## Order

1. Prompt call, for one hand-placed folder, from a script.
2. Labeled requests are written in `data/labels.json`. The live score is still waiting on `API_KEY_MF_AZURE_OPENAI`. Each label names the folder to read.
3. Local Flask pages. The dropdown selects the folder.
4. Blob Storage is wired. With `AZURE_STORAGE_CONNECTION_STRING` unset, the working copy stays under `data/working`. When it is set, files are blobs and reset copies the seed over them. Tests use a fake container. Place the folders in the real container by hand.
5. App Service files are in the repo. The site is not hosted. Startup command: `bash startup.sh`. Enter `API_KEY_MF_AZURE_OPENAI` and `AZURE_STORAGE_CONNECTION_STRING` in the portal. Do not commit the values.

High complexity moves the completion date. Medium moves it only when `buffer_days` is below that project's `small_buffer_days`. Low leaves the date. A new feature or a changed need does not slide the current date. Equipment checkout has 10 buffer days. Lab room booking has 4.
