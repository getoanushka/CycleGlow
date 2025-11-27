CycleGlow Backend — Run & Test Guide

This repository contains a FastAPI backend that provides hormonal-cycle-based skincare recommendations.

Summary of recent changes made for local testing
- `backend/server.py`: added a safe fallback when `emergentintegrations` is not installed so the server can run without that package. Also adjusted auth to return `401` for missing credentials.
- `run_inprocess_tests.py`: a helper to run the existing `backend_test.py` suite in-process using FastAPI's `TestClient` and a small pymongo-backed async shim. This avoids needing a separate `uvicorn` process for CI-style runs.

Prerequisites
- Python 3.10+ installed
- MongoDB reachable at the URL in `backend/.env` (default: `mongodb://localhost:27017`). You can run MongoDB locally or with Docker:

```powershell
docker run -d -p 27017:27017 --name local-mongo mongo:7
```

Quick start (recommended minimal install)
1. From repository root:
```powershell
cd "C:\Users\anushka srivastava\Desktop\cycleglow"
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install fastapi uvicorn python-dotenv motor pymongo bcrypt PyJWT pydantic python-multipart python-jose requests email-validator httpx
```

2. Verify `backend/.env` contains correct values (especially `MONGO_URL` and `DB_NAME`).

3. Start server (dev mode, port 8000):
```powershell
python -m uvicorn backend.server:app --reload --port 8000
```

Manual test run against running server
```powershell
python -c "from backend_test import SkincareAPITester; import sys; sys.exit(SkincareAPITester(base_url='http://localhost:8000').run_all_tests())"
```

In-process tests (no external uvicorn required)
- Use `run_inprocess_tests.py` to run the full `backend_test.py` suite in-process. This uses `TestClient` and a small shim so the existing tests run reliably in this environment.

```powershell
.venv\Scripts\Activate.ps1
python run_inprocess_tests.py
```

Notes and troubleshooting
- `emergentintegrations==0.1.0` is not available on PyPI. The server contains a fallback so endpoints depending on AI will return a short fallback string until the package and API key are provided.
- If tests fail with connection errors, ensure the server is running and listening on the correct port and that `MONGO_URL` is reachable.
- To remove the in-process test helper later, delete `run_inprocess_tests.py` and run the test harness against a live server.

If you'd like, I can:
- commit these changes to a new branch and open a short `CHANGELOG.md` entry, or
- revert the testing shim and keep only instructions for running against `uvicorn`.

Feel free to tell me which you prefer or paste any error you hit while running these steps and I'll fix it.
