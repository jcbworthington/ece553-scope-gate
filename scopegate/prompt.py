"""Ask the homework model about one hand-placed project folder.

The caller passes the dropdown id. This module reads that folder, pastes every
file into one user message, and calls client.responses.create. It does not
create projects, and it does not log the API key.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path

from scopegate.model import (
    Complexity,
    Outcome,
    Project,
    RecordError,
    affects_current_date,
    client_message,
)
from scopegate.seed import SEED_ROOT, load_project

API_KEY_ENV = "API_KEY_MF_AZURE_OPENAI"
AZURE_ENDPOINT = "https://mf-ece553-gxxxx6789.services.ai.azure.com/"
API_VERSION = "2025-03-01-preview"
DEPLOYMENT = "ece553fall2026-gpt-6-luna-2026-09-22"

_REPLY_KEYS = {"outcome", "complexity", "quotes", "reason"}
_ISO_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


class PromptError(RecordError):
    """The model reply could not be used, or the call could not be made."""


@dataclass(frozen=True)
class Draft:
    project_id: str
    outcome: Outcome
    complexity: Complexity
    quotes: tuple[str, ...]
    reason: str
    date_moved: bool
    message: str


def build_user_message(project: Project, request_text: str) -> str:
    """One user message. The role sits in the text, as in the homework notebook."""
    request = request_text.strip()
    return f"""You are a contract analyst for a fixed-scope project. Read only the project files below.

Client request:
{request}

Project files:
{project.prompt_text()}
Reply with one JSON object and no other text. Use exactly these keys:
- outcome: same_need, new_feature, need_changed, rejected, or not_clear
- complexity: low, medium, or high
- quotes: an array of short excerpts copied from the project files
- reason: one sentence

Choose outcome this way:
- same_need: the request is still the original need or an existing requirement.
- new_feature: extra work in the same product that could wait until after delivery, including items already listed as out of scope.
- need_changed: the request replaces what the project is for.
- rejected: the request does not belong in this product at all, now or later. Unrelated work is rejected, not a new feature.
- not_clear: the request is too vague to compare to the original need, the requirements, or out of scope (for example "make it good" or "make it better"). Do not guess. Use an empty quotes array.

Do not invent a due date. Do not add a date, a buffer, or any other key.
"""


def _json_object(text: str) -> dict:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if len(lines) < 3 or not lines[-1].startswith("```"):
            raise PromptError("Model reply was not a JSON object.")
        stripped = "\n".join(lines[1:-1]).strip()
    try:
        data = json.loads(stripped)
    except json.JSONDecodeError as exc:
        raise PromptError("Model reply was not a JSON object.") from exc
    if not isinstance(data, dict):
        raise PromptError("Model reply was not a JSON object.")
    return data


def _require_reply_keys(data: dict) -> None:
    if set(data) != _REPLY_KEYS:
        raise PromptError(
            "Model reply keys must be outcome, complexity, quotes, and reason. "
            "A due date from the model is not used."
        )


def _invented_dates(raw: str, pasted: str) -> list[str]:
    return [found for found in _ISO_DATE.findall(raw) if found not in pasted]


def parse_reply(text: str, project: Project) -> Draft:
    """Turn model text into a draft. The date flag comes from the project rule."""
    data = _json_object(text)
    _require_reply_keys(data)
    pasted = project.prompt_text()
    invented = _invented_dates(text, pasted)
    if invented:
        raise PromptError(
            "Model reply includes a date that is not in the project folder: "
            + ", ".join(invented)
        )

    try:
        outcome = Outcome(data["outcome"])
    except ValueError as exc:
        raise PromptError(
            "outcome must be same_need, new_feature, need_changed, rejected, or not_clear."
        ) from exc
    try:
        complexity = Complexity(data["complexity"])
    except ValueError as exc:
        raise PromptError("complexity must be low, medium, or high.") from exc

    quotes = data["quotes"]
    if not isinstance(quotes, list) or not all(isinstance(quote, str) for quote in quotes):
        raise PromptError("quotes must be a list of strings from the project folder.")
    in_folder = [quote for quote in quotes if quote.strip() and quote in pasted]
    if outcome is Outcome.NOT_CLEAR:
        quotes = in_folder
    else:
        if not quotes or not all(quote.strip() for quote in quotes):
            raise PromptError(
                "quotes must be a non-empty list of strings from the project folder."
            )
        if len(in_folder) != len([quote for quote in quotes if quote.strip()]):
            raise PromptError("A quote is not in the project folder.")
        quotes = in_folder

    reason = data["reason"]
    if not isinstance(reason, str) or not reason.strip():
        raise PromptError("reason must be a non-empty string.")

    date_moved = affects_current_date(project, outcome, complexity)
    return Draft(
        project_id=project.id,
        outcome=outcome,
        complexity=complexity,
        quotes=tuple(quotes),
        reason=reason.strip(),
        date_moved=date_moved,
        message=client_message(outcome, date_moved),
    )


def _api_key() -> str:
    key = os.environ.get(API_KEY_ENV, "")
    if not key.strip():
        raise PromptError(
            f"{API_KEY_ENV} is not set. Export it in the environment before judging a request."
        )
    return key


def _homework_client(api_key: str):
    from openai import AzureOpenAI

    return AzureOpenAI(
        api_key=api_key,
        api_version=API_VERSION,
        azure_endpoint=AZURE_ENDPOINT,
    )


def judge_request(
    project_id: str,
    request_text: str,
    *,
    root: Path | None = None,
    client=None,
) -> Draft:
    """Judge one client request against the hand-placed folder selected by id."""
    if not project_id.strip():
        raise PromptError("Choose a project folder.")
    if not request_text.strip():
        raise PromptError("The client request is empty.")

    folder = (root or SEED_ROOT) / project_id
    if not folder.is_dir():
        raise PromptError(
            f"No hand-placed project folder named {project_id}. "
            "The app does not create projects."
        )
    project = load_project(folder)
    key = _api_key()
    model_client = client if client is not None else _homework_client(key)
    response = model_client.responses.create(
        model=DEPLOYMENT,
        input=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "input_text",
                        "text": build_user_message(project, request_text),
                    }
                ],
            }
        ],
    )
    reply = getattr(response, "output_text", None)
    if not isinstance(reply, str) or not reply.strip():
        raise PromptError("Model reply was empty.")
    return parse_reply(reply, project)
