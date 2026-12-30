# HR-Breaker

Give it your résumé and a job posting. A model writes a one-page PDF for that job, and eight checks look for invented facts, missing words from the posting and layout problems.

This is my version of [btseytlin/hr-breaker](https://github.com/btseytlin/hr-breaker), where the idea and most of the code come from. My changes are [at the end](#what-this-version-changes).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/diagrams/how-a-draft-is-checked.dark.svg">
  <img alt="A writer model reads your résumé and the job posting and writes one page. Eight checks read the draft: two compare it with your résumé, three read the page alone, three compare it with the posting. If a check fails, the draft goes back with the scores and reasons. The PDF is saved when all checks pass, or with a warning after the fifth draft." src="docs/diagrams/how-a-draft-is-checked.svg" width="840">
</picture>

Read the PDF before you send it. If the fifth draft still fails a check, the program saves it and prints `Warning: Not all filters passed`. Also, four of the checks are only the opinion of a model.

## Start

You need [uv](https://docs.astral.sh/uv/), Make, Git, a C compiler and Pango, the library that draws the text in the PDF.

```sh
# macOS
brew install pango gdk-pixbuf libffi jpeg-turbo
# Debian, Ubuntu
sudo apt-get install libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf-2.0-0 \
  libjpeg-dev zlib1g-dev libfreetype6-dev

make setup
cp .env.example .env        # then write your GEMINI_API_KEY into .env
uv run hr-breaker serve     # opens http://localhost:8899
```

In the browser, drop your résumé, add the posting as text or as a web address, and start. The page shows the scores of each draft while the program works.

**The similarity check needs a second key.** By default it uses OpenRouter and `OPENROUTER_API_KEY`. Without that key the check cannot run and counts as passed. To use your Gemini key for it as well, add this line to `.env`:

```sh
EMBEDDING_MODEL=gemini/gemini-embedding-001
```

Your résumé and the posting go to these model providers. The files stay on your computer, in `output/` and `.cache/`.

## Command line

```sh
uv run hr-breaker optimize resume.txt job.txt
uv run hr-breaker optimize resume.pdf https://example.com/job
```

The result is a file such as `output/1230_1051-62fc5a27ef7e_jane_doe_example_gmbh_data_engineer_en.pdf`. A folder next to it holds every draft.

| Option | Effect |
| --- | --- |
| `-i "Led a team of four in 2025"` | Adds a fact or a wish. The writer and the checks treat it as part of your résumé. |
| `-l ru` | Writes in Russian. The program can write English and Russian. By default it uses the language of the posting, or English if it does not know that language. |
| `-n 3` | Stops after three drafts. |
| `--seq` | Runs the checks one after the other and stops at the first failure. This saves model calls. By default all checks run at the same time. |
| `--no-shame` | Allows stronger wording. The limit for invented facts goes down from 0.9 to 0.6. |
| `-D` | Does not save the drafts. |

Some job pages refuse automatic requests. The program then tries the copy in the Wayback Machine, and after that a browser, which you install once with `uv run playwright install chromium`. If nothing works, save the posting as a text file.

### Several documents about you

A profile holds old résumés, project lists and publications. For each job the program picks the parts that fit.

```sh
uv run hr-breaker profile create "Jane Doe"
uv run hr-breaker profile add <id> cv-2023.pdf projects.md
uv run hr-breaker optimize --profile <id> job.txt
```

## Settings

[`.env.example`](.env.example) lists all settings: the models, the limit of each check, the number of drafts. The program calls models through [LiteLLM](https://docs.litellm.ai/docs/providers), so other providers work too. Set `PRO_MODEL` for the writer and the check for invented facts, `FLASH_MODEL` for the rest, and the key of that provider.

## What this version changes

HR-Breaker runs on your own computer and works with private documents. Four changes protect them, and the last one corrects a check:

- The web page answers only requests from this computer and from the page itself. Everyone else gets status 403.
- A model writes each page after it has read a posting from the web. When the page becomes a PDF, it cannot open files on your computer or web addresses.
- The program does not follow symbolic links in its own folders, `output/` and `.cache/`.
- An error message from a provider can contain your key or text from your résumé. The browser gets a short message, and the log leaves that text out.
- On the command line, the check for invented facts now also reads the text from `-i`. Before, a fact that you added yourself counted as invented.

It also runs on Python 3.12 to 3.14 and has a Makefile with Ruff, Pyrefly, Skylos and tests.

## Development

```sh
make format
make check     # lint, types, scan, tests
```

The tests need Pango, but no key. The loop is in [`orchestration.py`](src/hr_breaker/orchestration.py), the checks are in [`filters/`](src/hr_breaker/filters), the prompts in [`agents/`](src/hr_breaker/agents) and the design of the page in [`templates/`](templates).

Pillow comes from Git until a release has the fix for GHSA-rr9w-vmjp-9cg9. That is why the setup needs a C compiler.
