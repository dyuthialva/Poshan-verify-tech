# Final Demo Guide

## Windows PowerShell setup

```powershell
cd D:\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe demo.py reset

cd D:\Projects\Poshan-verify-tech\frontend
npm ci
```

## Start

Terminal 1:
```powershell
cd D:\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe demo.py
```

Terminal 2:
```powershell
cd D:\Projects\Poshan-verify-tech\frontend
npm run dev
```

Open `http://localhost:5173`.

## Prototype accounts

| Role | Passcode |
|---|---|
| AWW | `demo-aww` |
| Supervisor | `demo-sup` |
| Healthcare Professional | `demo-hc` |
| CDPO | `demo-cdpo` |

These are synthetic demo passcodes, not production credentials.

## Suggested walkthrough

1. Sign in.
2. Open Overview.
3. Open Verify and select `AWC-021`.
4. Explain the two independent warnings.
5. Open Prioritise and identify urgent and vulnerable-child queues.
6. Open Act & Close and show assignment, assessment, referral and closure rules.
7. Use sync once and explain that 7 referrals can import without adding duplicate centres/children/measurements.
8. Open Evaluation and distinguish selection yield from confirmation yield.
9. State that all people and records are synthetic.

## Reset

Stop both servers, then:
```powershell
cd D:\Projects\Poshan-verify-tech\backend
.\.venv\Scripts\python.exe demo.py reset
```
