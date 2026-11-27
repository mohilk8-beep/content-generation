<<<<<<< HEAD
# Scheduled content generation

This project generates one article per run using two API calls: the first
creates a draft from a topic request, and the second refines that draft with the
editorial prompt. OpenAI is the default provider. Drafts are saved under
`outputs/drafts/`, and refined articles under `outputs/final/`.

## Queue topics

Add a Markdown file under `input/topics/` with `## Topic` and `## Context`
sections. Add its filename to the table in `input/queue.md` with status
`queued`. Keep one row at `generate` for the next topic. On success, it becomes
`completed` and the first queued topic becomes `generate`. On failure, it
becomes `failed`; change it back to `generate` to retry.

## Run locally

Create an API key in the [OpenAI API platform](https://platform.openai.com/api-keys)
and keep it private. API usage requires available API credits and is billed
separately from ChatGPT subscriptions.

In PowerShell, set the key for the current terminal session:

```powershell
$env:OPENAI_API_KEY = "paste-your-key-here"
```

The default provider is OpenAI, using `gpt-4.1-mini`. Set `OPENAI_MODEL` to
choose another model.

To use Gemini instead, create a key in [Google AI Studio](https://aistudio.google.com/app/apikey),
set `CONTENT_PROVIDER` to `gemini`, and provide `GEMINI_API_KEY`. The model is
selected by `GEMINI_MODEL`.

For GitHub Actions, open repository **Settings > Secrets and variables >
Actions**. Choose **New repository secret**, name it `OPENAI_API_KEY`, and set
its value to your key. To use Gemini in Actions, set repository variable
`CONTENT_PROVIDER` to `gemini` and add the `GEMINI_API_KEY` repository secret.
Optional repository variables `OPENAI_MODEL` and `GEMINI_MODEL` select models.

Do not put API keys in Python code, Markdown files, or commits.

Install the Python packages in the project environment:

```sh
python -m pip install -r requirements.txt
```

Then run:

```sh
python src/generate_article.py
```

## GitHub Actions

The workflow runs every Monday at 03:00 UTC and can also be started manually
from the Actions tab. It commits generated files and the queue status update
using the repository's `GITHUB_TOKEN` (enable Actions write access in repository
settings if pushes are blocked).
=======
# content-generation
>>>>>>> 511322327bf17b64cd91e9dc82028be5fdc7dfd0
