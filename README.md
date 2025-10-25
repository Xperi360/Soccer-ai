Military Housing Legal/Compliance Engine (FastAPI)

Run:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Key endpoints:
- POST /rules/seed
- POST /rules/set-2025?enacted=true&lock_ui=true
- POST /toggles/properties {name, location_code}
- PUT /toggles/properties/{id}/enforce-1yr-toggle {enforce_1yr_cap}
- GET /toggles/properties/{id}/enforce-1yr-toggle
- POST /leases {property_id,...}
- POST /leases/{id}/renew {property_id,...}
- POST /notices/generate
- POST /notices/{notice_id}/evidence (multipart)
- POST /strikes/send {lease_id, strike_number}
- POST /strikes/{lease_id}/action/{action}
- GET /strikes/{lease_id}/state
