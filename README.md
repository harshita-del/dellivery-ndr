# Dellivery NDR Rescue

An AI-powered delivery recovery platform that helps D2C brands reduce Return-to-Origin (RTO) losses by recovering failed COD deliveries through conversational AI.

## Live Demo

- **Frontend:** https://dellivery-ndr-frontend-three.vercel.app/
- **Backend API:** https://dellivery-ndr-api-djhw.onrender.com
- **API Documentation:** https://dellivery-ndr-api-djhw.onrender.com/docs

## Problem

Failed delivery attempts create avoidable costs for D2C businesses. Customers may be unavailable, unreachable, or unable to receive their orders.

Dellivery NDR Rescue turns these failed deliveries into recovery opportunities through an AI-powered customer conversation and automated delivery actions.

## Key Features

- TMS integration to fetch NDR events and shipment information.
- AI-powered customer conversations using Gemini.
- Intent detection and structured agent decisions.
- Collection of missing delivery preferences.
- Explicit customer confirmation before scheduling a reattempt.
- Recovery actions with idempotency and duplicate protection.
- Shipment and recovery-action persistence in PostgreSQL.
- Operations dashboard APIs.
- React-based customer-facing chat interface.

## Architecture

```text
TMS Sandbox
    |
    v
FastAPI Backend
    |
    +---- NDR Ingestion and Sync
    |
    +---- Shipment and Recovery Services
    |
    +---- AI Agent (Gemini)
    |
    +---- PostgreSQL (Neon)
    |
    v
Customer Chat Interface
    |
    v
Confirmed Recovery Action
    |
    v
TMS Write-back

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI | Gemini |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy, Alembic |
| Integrations | TMS Sandbox |
| Deployment | Vercel, Render |

## Testing

Backend:

```powershell
cd backend
uv run python -m pytest -q

## Deployment

- Frontend: https://dellivery-ndr-frontend-three.vercel.app/
- Backend: https://dellivery-ndr-api-djhw.onrender.com
- API Documentation: https://dellivery-ndr-api-djhw.onrender.com/docs
- Database: Neon PostgreSQL

## Current Status

- [x] Backend APIs and database
- [x] TMS integration and NDR synchronization
- [x] Gemini-powered agent conversation flow
- [x] Customer confirmation flow
- [x] Duplicate recovery-action protection
- [x] Production backend deployment
- [x] Production frontend deployment
- [x] Production customer-chat flow verified
- [x] Backend tests passing (26 tests)

---

**Dellivery NDR Rescue** — AI-powered recovery for failed deliveries.
