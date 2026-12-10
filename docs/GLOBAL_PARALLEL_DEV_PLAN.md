# Global Parallel Development & Consistency Plan

**Project:** `cctv-fire-vision`  
**Purpose:** Master coordination plan enabling **Model Training**, **Backend**, **Frontend**, and **Data/Evaluation** to work in parallel with zero naming, schema, or merge conflicts.

**Track Plans:**
- **Master Spec & JSON Contract:** [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md)
- **Backend Track:** [BACKEND_DEV_PLAN.md](BACKEND_DEV_PLAN.md)
- **Frontend Track:** [FRONTEND_DEV_PLAN.md](FRONTEND_DEV_PLAN.md)
- **Phase 1 Engineering Schedule:** [Phase_1_Implementation_Plan_3_Member_Split (1).docx](Phase_1_Implementation_Plan_3_Member_Split%20(1).docx)

---

## 1. Directory Isolation (Zero Merge Conflicts)

Each parallel track owns distinct directories. Do not edit files outside your track without a PR review from the owning track:

| Track | Primary Focus | Owned Paths |
| :--- | :--- | :--- |
| **Model & Physics** | YOLO11s (`P3`/`P4`), ConvLSTM, Farnebäck flow | `model/detectors/`, `model/temporal/`, `model/physics/`, `data/feature_cache/`, `outputs/weights/` |
| **Data & Eval** | Frame extraction, sliding windows, metrics, Poisson CI | `model/data/`, `model/eval/`, `data/manifests/`, `run_eval.py` |
| **Backend & Gate** | `PersistenceGate`, FastAPI REST/WebSocket service | `backend/decision/`, `backend/api/`, `tests/test_gate.py`, `tests/test_api.py` |
| **Frontend UI** | Dashboard, bbox overlay, timeline, telemetry | `frontend/my-app/` (and `frontend/src/`) |
| **Shared (Locked)** | Config, dependencies, Docker, contracts | `shared/configs/config.yaml`, `shared/contracts/`, `requirements.txt`, `Dockerfile` |

---

## 2. Global Consistency Rules (Mandatory for All Tracks)

1. **Single Config Source (`shared/configs/config.yaml`)**
   - Never hardcode thresholds (`fire_threshold`, `smoke_threshold`, `n_of_m_required: 3`, `n_of_m_window: 5`, `window_size: 8`, `image_size: [640, 640]`) in Python, FastAPI, or Frontend code.
   - All Python modules read from `shared/configs/config.yaml`; Frontend reads active config/metrics via `GET /api/v1/metrics/summary`.

2. **Single Enum & Naming Convention**
   - **JSON keys:** Strictly `snake_case` everywhere (Python, JSON, TypeScript API types).
   - **Unit suffixes:** Always include units in field names: `_sec`, `_ms`, `_per_hour`, `_xyxy`.
   - **State enum:** `AlertState` (`"smoke"`, `"fire"`, `"uncertain"`, `"no_event"`) is defined **once** in `backend/decision/state.py` and imported into `backend/api/schemas.py`. Never redefine raw state strings elsewhere.
   - **Class IDs:** `0: "fire"`, `1: "smoke"` in YOLO11s; `0: "no_event"`, `1: "fire"`, `2: "smoke"` in `TemporalConvLSTM`.

3. **Latency Separation Rule**
   - Always keep `inference_latency_ms` (`< 80 ms/window` compute time) and `ttd_sec` (`3–6 s` emergence-to-alert delay) as separate fields. Never merge them.

---

## 3. Contract-First Parallel Sync Workflow

```text
  backend/decision/state.py + backend/api/schemas.py  (Single Source of Truth)
                     │
                     ▼  (FastAPI exports OpenAPI schema)
         shared/contracts/openapi.json
                     │
         ┌───────────┴───────────┐
         ▼                       ▼
  Backend (pytest)       Frontend (openapi-typescript)
  Validates responses    Generates frontend/my-app/src/types/api.d.ts
```

### How Parallel Work Stays Unblocked
1. **Day 1 Contract Lock:** Backend defines `backend/api/schemas.py` matching [BACKEND_FRONTEND_SPEC.md](BACKEND_FRONTEND_SPEC.md#12-canonical-json-output-schema-per-window-inference-result) and exports `shared/contracts/openapi.json`.
2. **Frontend Auto-Generates Types:**
   ```powershell
   npx openapi-typescript shared/contracts/openapi.json -o frontend/my-app/src/types/api.d.ts
   ```
   Frontend never hand-writes API DTOs. Any schema change fails `tsc --noEmit` immediately.
3. **Mock-First Integration:**
   - **Backend** runs with `MOCK_MODE=true` feeding synthetic `FrameEvidence` through the real `PersistenceGate` so Frontend can connect over `http://localhost:8000` immediately.
   - **Frontend** runs with `sampleEvents.ts` offline until Backend is live, routing all API calls through a single adapter (`frontend/my-app/src/services/apiClient.ts`).
4. **Seamless Model Drop-In:**
   - When **Model Training** completes, weights are placed at `outputs/weights/yolo11s_fire_smoke.pt` and `outputs/weights/convlstm_64ch.pt`.
   - Switching `MOCK_MODE=false` on the Backend activates live inference with **zero changes** to the Frontend or API contract.

---

## 4. Git Branching & Pre-Merge Gate

- **Branch naming:**
  - `feat/model-<task>` (Member 2)
  - `feat/data-eval-<task>` (Member 1)
  - `feat/backend-<task>` (Backend)
  - `feat/frontend-<task>` (Frontend)
- **Contract-change rule:** Any PR modifying `shared/configs/config.yaml`, `backend/decision/state.py`, or `backend/api/schemas.py` must regenerate `shared/contracts/openapi.json` in the same PR and get sign-off from both Backend and Frontend leads.
- **Pre-merge verification checklist:**
  - Python / Backend: `pytest -v` and `python run_eval.py --config shared/configs/config.yaml --dry-run` pass.
  - Frontend: `npm run build` / `tsc --noEmit` passes against generated `api.d.ts`.
  - Docker: `docker build --pull=false -t cctv-fire-vision:phase1 .` and `docker run --rm cctv-fire-vision:phase1 pytest -v` pass.
