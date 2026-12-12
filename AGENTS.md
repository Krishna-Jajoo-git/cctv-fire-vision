# AI Agent Guidelines — `cctv-fire-vision`

Follow these rules whenever modifying code, docs, or configuration in this repository:

## 1. Git & Version Control
- **No Automatic Commits or Pushes:** Never run `git commit`, `git push`, `git reset --hard`, or rewrite git history automatically. Only commit or push when the user explicitly asks you to.

### 1.1 Fork Sync & Pull Request Protocol (IMPORTANT)
This repo is a fork. Remotes: `origin` = `meeta13-byte/cctv-fire-vision` (the fork), `upstream` = `Krishna-Jajoo-git/cctv-fire-vision` (Krishna's repo). Follow this flow exactly. It exists because squash merges and PRs aimed at several branches kept putting the fork out of sync.

- **One working branch:** the fork's `main` is the only branch used for work. Do not create or use other long-lived branches (`Meet`, `eval-command`, etc.), and do not open PRs from them.
- **Sync before any work, and before any PR:**
  ```
  git fetch upstream
  git checkout main
  git merge --ff-only upstream/Meet    # never upstream/main, never a plain merge
  git push origin main
  ```
  If `--ff-only` fails, stop and tell the user. Do not force it.
- **PR target:** open every PR from `meeta13-byte:main` into `Krishna-Jajoo-git:Meet`. **Never open a PR into Krishna's `main`.** Krishna merges `Meet` into his `main` himself in a second PR.
- **One PR at a time:** before creating a PR, run `gh pr list --repo Krishna-Jajoo-git/cctv-fire-vision --state open` and do not create a duplicate. Do not use GitHub's "Compare & pull request" banner for any other branch.
- **Merge style:** ask Krishna to use **Create a merge commit** or **Rebase and merge** for both PRs, never squash. Say so in the PR body.
- **If a squash merge happens anyway** (fork `main` shows "ahead and behind" with identical content): first confirm with `git diff --quiet upstream/Meet origin/main` that the trees match, then tell the user and, only if they approve, run `git fetch upstream && git reset --hard upstream/Meet && git push --force-with-lease origin main`.
- **Never** commit directly to Krishna's branches, force-push to `upstream`, or push to `origin` without the user asking. Prefer `--force-with-lease` over `--force`, and always state what will be overwritten and how to roll back first.
- **Before opening a PR:** run the checks in section 5 and keep `docs/TECHNICAL_GUIDE.md` current (section 3).
- Keep the untracked `.hallmark/` folder out of every commit.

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
