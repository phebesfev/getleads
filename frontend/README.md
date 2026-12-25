# GetLeads Frontend

Vite + React UI for GetLeads.

## Local

```bash
npm install
npm run dev
```

Uses the Vite proxy to `http://127.0.0.1:8000` when `VITE_API_BASE` is empty.

## Railway

Set build-time `VITE_API_BASE` to the public backend URL (no trailing slash), e.g. `https://….up.railway.app`.
