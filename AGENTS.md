# AI Agent Guidelines — `cctv-fire-vision`

Follow these rules whenever modifying code, docs, or configuration in this repository:

## 1. Git & Version Control
- **No Automatic Commits or Pushes:** Never run `git commit`, `git push`, `git reset --hard`, or rewrite git history automatically. Only commit or push when the user explicitly asks you to.

## 2. Code Documentation & Comments
- **Always Document Functions & Classes:** Every new or edited function, method, and class must include a concise docstring explaining what it does, its inputs, and its return value.
- **Inline Comments:** Add brief inline comments explaining non-obvious business logic, tensor shape transformations, or state transitions.

## 3. Keep `docs/TECHNICAL_GUIDE.md` Up to Date
- **Mandatory Guide Update:** Whenever you create, rename, move, or delete any file or folder, update [docs/TECHNICAL_GUIDE.md](docs/TECHNICAL_GUIDE.md) in the same change (update the file structure tree, folder roles, and file-by-file roles table).

## 4. Architecture & Consistency Rules
- **Respect Top-Level Boundaries:**
  - `backend/` — FastAPI server (`backend/api/`) and temporal decision gate (`backend/decision/`)
  - `model/` — ML pipeline (`data/`, `detectors/`, `temporal/`, `physics/`, `eval/`, `deploy/`, `utils/`)
  - `frontend/` — React + Vite dashboard (`frontend/my-app/`)
  - `shared/` — Single source of truth for config (`shared/configs/config.yaml`) and OpenAPI contract (`shared/contracts/openapi.json`)
- **Single Source of Truth:**
  - Read thresholds and model hyperparameters from `shared/configs/config.yaml`; never hardcode them.
  - Import `AlertState` from `backend/decision/state.py`; never redefine state strings.
  - If you modify `backend/api/schemas.py` or `backend/api/routes.py`, re-export `shared/contracts/openapi.json`.

## 5. Verification Before Finishing
- After any Python change, run:
  ```powershell
  .\.venv\Scripts\python.exe run_eval.py --config shared/configs/config.yaml --dry-run
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- Report only directly observed test and command results.
