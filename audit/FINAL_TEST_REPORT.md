# Final Test Report

Verification date: 2026-12-15

## Backend

Command:
```powershell
cd D:\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe -m pytest -v
```

Final result: **28 passed in 19.43 seconds** on Python 3.11.9 / pytest 8.4.2.

The suite covers health/error responses, mock tracker and sync, models/synthetic generation, quality checks, RBAC, escalation/exclusions, WHO checks and workflows.

## Frontend

```powershell
cd D:\Projects\Poshan-verify-tech\frontend
npm run lint
npm run build
```

- ESLint: passed, no findings.
- Vite production build: passed; 2057 modules transformed; `dist/` generated.
- Build time: 6.37 seconds.

## Live startup

- Backend demo startup: passed on `127.0.0.1:5000`.
- Frontend Vite startup: passed on `127.0.0.1:5173`.
- `GET /api/health`: HTTP 200, database connected.
- Frontend root: HTTP 200, `text/html`.

## Live API verification

- Quality summary: HTTP 200; 30 centres, 10,800 slots, 10,545 measurements, 255 missing.
- Priority API: HTTP 200; 1,800 registered synthetic children.
- Prototype CDPO login: HTTP 200 with prototype permissions.
- Invalid passcode: HTTP 401.
- Mock sync: HTTP 200; 7 referrals imported, 12,630 records skipped, 0 validation errors.
- Sync repeat/scheduled behaviour was not independently browser-tested.

## Demo reset

`python demo.py reset` initially exposed a Flask session-context crash outside a request. The crash was fixed by treating no-request-context calls as unauthenticated. The reset then completed with `Synthetic demo ready`.

## Not executed

- Browser automation and screenshots were unavailable in this session.
- Live government integration was not attempted.
- Field, clinical and stakeholder validation were not performed.
