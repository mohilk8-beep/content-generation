
from __future__ import annotations

import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from google import genai
from google.genai import errors as genai_errors
from openai import APIError as OpenAIAPIError
from openai import OpenAI


ROOT = Path(__file__).resolve().parents[1]  # Project root directory.
QUEUE_FILE = ROOT / "input" / "queue.md"  # Topic queue Markdown file.
TOPIC_DIR = ROOT / "input" / "topics"  # Directory containing topic requests.
PROMPT_DIR = ROOT / "prompts"  # Prompt template directory.
INTERMEDIATE_DIR = ROOT / "outputs" / "drafts"  # Draft output directory.
FINAL_DIR = ROOT / "outputs" / "final"  # Refined output directory.
PROVIDER = os.getenv("CONTENT_PROVIDER", "openai").strip().lower()
MODEL = os.getenv(
    "GEMINI_MODEL" if PROVIDER == "gemini" else "OPENAI_MODEL",
    "gemini-3.8-flash" if PROVIDER == "gemini" else "gpt-4.1-mini",
)
ROW_RE = re.compile(
    r"^\|\s*([^|]+?)\s*\|\s*(generate|queued|completed|failed|done)\s*(?:\|.*)?$",
    re.I,
)


# Read the topic queue and return its text and parsed rows.
def read_queue() -> tuple[str, list[dict[str, str]]]:
    text = QUEUE_FILE.read_text(encoding="utf-8")  # Entire queue file contents.
    rows: list[dict[str, str]] = []  # Parsed topic rows.
    for line_number, line in enumerate(text.splitlines()):
        match = ROW_RE.match(line)
        if match:
            row = {
                "filename": match.group(1).strip(),
                "status": match.group(2).lower(),
                "line": str(line_number),
            }
            if row["status"] == "done":
                row["status"] = "completed"
            rows.append(row)
    return text, rows


# Write a topic's status and generation details to its queue row.
def save_topic_result(
    queue_text: str,
    row: dict[str, str],
    status: str,
    finished_at: str,
    intermediate: str = "",
    final: str = "",
    run_notes: str = "",
) -> None:
    lines = queue_text.splitlines(keepends=True)
    line_index = int(row["line"])
    header_line = next(
        line
        for line in lines
        if "| filename |" in line.casefold() and "| status |" in line.casefold()
    )
    headers = [
        header.strip().casefold()
        for header in header_line.strip().strip("|").split("|")
    ]

    intermediate_words = len(intermediate.split()) if intermediate else ""
    final_words = len(final.split()) if final else ""
    intermediate_tokens = round(intermediate_words * 1.4) if intermediate else ""
    final_tokens = round(final_words * 1.4) if final else ""
    clean_run_notes = (
        run_notes.replace("|", "\\|")
        .replace("\r", " ")
        .replace("\n", " ")
    )
    values = {
        "filename": row["filename"],
        "status": status,
        "last run (ist)": finished_at,
        "initial draft words": str(intermediate_words),
        "final draft words": str(final_words),
        "initial draft tokens": str(intermediate_tokens),
        "final draft tokens": str(final_tokens),
        "ai provider": PROVIDER,
        "ai model": MODEL,
        "run notes": clean_run_notes,
    }
    cells = [values.get(header, "") for header in headers]
    lines[line_index] = "| " + " | ".join(cells) + " |\n"
    QUEUE_FILE.write_text("".join(lines), encoding="utf-8")


# Fill a prompt template with the supplied values.
def render_prompt(template_name: str, **values: str) -> str:
    template_path = PROMPT_DIR / template_name
    template = template_path.read_text(encoding="utf-8")

    for key, value in values.items():
        placeholder = "{{" + key + "}}"
        template = template.replace(placeholder, value)

    unresolved = re.findall(r"\{\{\s*\w+\s*\}\}", template)
    if unresolved:
        placeholder_list = ", ".join(unresolved)
        raise ValueError(
            f"Unfilled placeholders in {template_name}: {placeholder_list}"
        )
    return template


# Send a prompt to the selected model and return its response.
def generate(client: object, prompt: str) -> str:
    if PROVIDER == "gemini":
        for attempt in range(3):
            try:
                response = client.models.generate_content(
                    model=MODEL,
                    contents=prompt,
                )  # type: ignore
                result = (response.text or "").strip()
                break
            except genai_errors.APIError as error:
                is_temporary_unavailable = getattr(error, "code", None) == 503
                has_retries_remaining = attempt < 2

                if is_temporary_unavailable and has_retries_remaining:
                    wait_seconds = 2 ** (attempt + 1)
                    time.sleep(wait_seconds)
                    continue
                if is_temporary_unavailable:
                    raise RuntimeError(
                        f"Gemini model {MODEL} is temporarily experiencing high demand. "
                        "Wait a few minutes and rerun the script."
                    ) from None
                raise RuntimeError(
                    f"Gemini API request failed ({error}). Check your API key and quota at "
                    "https://aistudio.google.com/app/apikey."
                ) from None
    else:
        try:
            response = client.responses.create(
                model=MODEL,
                input=prompt,
            )  # type: ignore
            result = response.output_text.strip()
        except OpenAIAPIError as error:
            raise RuntimeError(
                f"OpenAI API request failed ({error}). Check API billing and limits at "
                "https://platform.openai.com/settings/organization/billing/."
            ) from None
    if not result:
        raise RuntimeError("The model returned an empty response")
    return result + "\n"


# Extract the topic and context sections from a Markdown file.
def topic_fields(source: str) -> tuple[str, str]:
    sections = re.split(r"^##\s+", source, flags=re.M)
    found: dict[str, str] = {}

    for section in sections[1:]:
        heading, _, body = section.partition("\n")
        found[heading.strip().lower()] = body.strip()

    if not found.get("topic") or not found.get("context"):
        raise ValueError(
            "Topic Markdown must include non-empty '## Topic' and '## Context' sections"
        )
    return found["topic"], found["context"]


def main() -> int:
    """Run both generation steps and advance the queue; return an exit code."""
    if PROVIDER not in {"gemini", "openai"}:
        print("CONTENT_PROVIDER must be either 'gemini' or 'openai'", file=sys.stderr)
        return 2
    if PROVIDER == "gemini":
        api_key_name = "GEMINI_API_KEY"
    else:
        api_key_name = "OPENAI_API_KEY"

    api_key = os.getenv(api_key_name)
    if not api_key:
        print(
            f"{api_key_name} is required when CONTENT_PROVIDER={PROVIDER}",
            file=sys.stderr,
        )
        return 2

    queue_text, rows = read_queue()
    active: list[dict[str, str]] = []
    for row in rows:
        if row["status"] == "generate":
            active.append(row)

    if not active:
        print("No topic is marked generate; nothing to do.")
        return 0
    if len(active) != 1:
        raise ValueError("queue.md must have exactly one row with status 'generate'")

    filename = active[0]["filename"]
    topic_path = (TOPIC_DIR / filename).resolve()
    topic_directory = TOPIC_DIR.resolve()

    if topic_path.parent != topic_directory or topic_path.suffix.lower() != ".md":
        raise ValueError(
            "Queue entry must be a Markdown filename directly under input/topics/: "
            f"{filename}"
        )

    if not topic_path.is_file() or topic_path == QUEUE_FILE.resolve():
        raise FileNotFoundError(f"Topic file does not exist: {topic_path}")

    source = topic_path.read_text(encoding="utf-8")
    topic, context = topic_fields(source)
    name = topic_path.stem
    intermediate_path = INTERMEDIATE_DIR / f"{name}.md"
    final_path = FINAL_DIR / f"{name}.md"

    if PROVIDER == "gemini":
        client = genai.Client(api_key=api_key)
    else:
        client = OpenAI(api_key=api_key)

    first_prompt = render_prompt(
        "draft-article.md",
        topic=topic,
        context=context,
    )
    try:
        first_draft = generate(client, first_prompt)
    except RuntimeError as error:
        finished_at = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
        save_topic_result(
            queue_text,
            active[0],
            "failed",
            finished_at,
            run_notes=str(error),
        )
        print(error, file=sys.stderr)
        print(
            f"Marked {filename} as failed. Set its status to generate in "
            "input/queue.md to retry.",
            file=sys.stderr,
        )
        return 1
    INTERMEDIATE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )
    intermediate_path.write_text(first_draft, encoding="utf-8")

    second_prompt = render_prompt(
        "refine-article.md",
        topic=topic,
        context=context,
        initial_draft=first_draft,
    )
    try:
        final_article = generate(client, second_prompt)
    except RuntimeError as error:
        finished_at = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
        save_topic_result(
            queue_text,
            active[0],
            "failed",
            finished_at,
            intermediate=first_draft,
            run_notes=str(error),
        )
        print(error, file=sys.stderr)
        print(
            f"Marked {filename} as failed. The intermediate draft was saved. "
            "Set its status to generate in input/queue.md to retry.",
            file=sys.stderr,
        )
        return 1
    FINAL_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )
    final_path.write_text(final_article, encoding="utf-8")

    finished_at = datetime.now(ZoneInfo("Asia/Kolkata")).isoformat(timespec="seconds")
    save_topic_result(
        queue_text,
        active[0],
        "completed",
        finished_at,
        intermediate=first_draft,
        final=final_article,
    )

    lines = QUEUE_FILE.read_text(encoding="utf-8").splitlines(keepends=True)
    next_row = None
    for row in rows:
        if row["status"] == "queued":
            next_row = row
            break

    if next_row:
        index = int(next_row["line"])
        cells = [cell.strip() for cell in lines[index].strip().strip("|").split("|")]
        cells[1] = "generate"
        lines[index] = "| " + " | ".join(cells) + " |\n"
    updated_queue = "".join(lines)
    QUEUE_FILE.write_text(updated_queue, encoding="utf-8")
    print(f"Generated {final_path.relative_to(ROOT)}; completed {filename}.")
    if next_row:
        print(f"Next topic marked generate: {next_row['filename']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
