# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
make install   # install dependencies (pip3 --break-system-packages)
make serve     # start FastAPI server at http://localhost:8001
make add       # analyze a job posting via DeepSeek AI (reads stdin)
```

Equivalents via Python: `python run.py install|serve|add`

## Architecture

Three-layer app with no build step and no test suite:

**`database.py`** — thin SQLite wrapper. `get_conn()` returns a connection with `row_factory = sqlite3.Row`. `init_db()` creates the `jobs` table (called at FastAPI startup). DB file is `jobs.db` at the project root.

**`api.py`** — FastAPI app with five REST endpoints (`GET /api/jobs`, `GET /api/jobs/{id}`, `POST /api/jobs`, `PATCH /api/jobs/{id}`, `DELETE /api/jobs/{id}`). Mounts `static/` at `/` after all API routes. `PATCH` silently ignores `None` fields, so partial updates only touch provided fields. `referral_requested` is stored as `INTEGER 0/1` and cast explicitly on update.

**`cli.py`** — standalone CLI that reads a job description from stdin, calls DeepSeek (`deepseek-chat` via the OpenAI SDK with `base_url="https://api.deepseek.com"`), receives structured JSON, saves an adapted LaTeX resume to `resume/`, writes the job to the DB, and copies the recruiter message to the clipboard (`xclip` or `xsel`).

**`static/`** — vanilla JS Kanban board (no framework, no bundler). `app.js` renders five status columns, handles drag-and-drop between columns (updating status via `PATCH`), and opens a detail modal. The `esc()` helper sanitizes all user-supplied strings before inserting into HTML.

**`resume/`** — LaTeX source files. `resume.tex` is the base resume; adapted copies are named `resume_{company}_{role}.tex` (truncated to 18 chars each).

## Job Status Values

`salva` → `aplicada` → `em_processo` → `oferta` | `arquivada`

Dragging a card from `salva` to `aplicada` automatically sets `applied_at`.

## Environment

Requires `DEEPSEEK_API_KEY` in `.env` (see `.env.example`). Only used by `cli.py add`; the web server works without it.
