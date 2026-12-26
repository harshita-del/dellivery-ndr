# Dellivery NDR Rescue

An AI-powered delivery recovery platform that helps D2C brands reduce Return-to-Origin (RTO) losses by recovering failed deliveries through conversational AI.

## Live Demo

- **Frontend:** https://dellivery-ndr-frontend-three.vercel.app/
- **Backend API:** https://dellivery-ndr-api-djhw.onrender.com
- **API Documentation:** https://dellivery-ndr-api-djhw.onrender.com/docs

## The Problem

Failed delivery attempts create avoidable costs for D2C businesses. Customers may be unavailable, unreachable, or unable to receive their orders.

Dellivery NDR Rescue transforms these delivery exceptions into recovery opportunities by enabling customers to communicate their preferences and confirm recovery actions through an AI-powered conversation.

## Key Features

- **TMS Integration:** Fetch shipment information and NDR events from the TMS sandbox.
- **Conversational AI:** Gemini-powered customer interaction.
- **Intent Detection:** Identify customer intent and generate structured agent decisions.
- **Preference Collection:** Gather missing delivery preferences through conversation.
- **Customer Confirmation:** Require explicit confirmation before executing proposed recovery actions.
- **Recovery Safeguards:** Idempotency and duplicate-action protection.
- **Persistent Data:** Store shipments, conversations, messages, and recovery actions in PostgreSQL.
- **Operations Dashboard:** Monitor shipment and recovery metrics.
- **Customer Interface:** React and TypeScript-based chat experience.

## System Architecture

```text
                  Customer
                     |
                     v
              React Frontend
                     |
                  HTTP API
                     |
                     v
              FastAPI Backend
                     |
          +----------+-----------+
          |          |           |
          v          v           v
       Shipment   AI Agent    Operations
       Services   (Gemini)    Dashboard
          |          |
          |          v
          |     Intent Detection
          |          |
          |          v
          |     Structured Decision
          |          |
          |          v
          |     Customer Confirmation
          |          |
          +----------+
                     |
                     v
              Recovery Service
                     |
             +-------+-------+
             |               |
             v               v
         PostgreSQL      TMS Write-back
             ^
             |
       NDR Ingestion
             |
             v
          TMS Sandbox
```

## AI Agent Workflow

1. The customer looks up a shipment using its brand and AWB.
2. The backend retrieves the shipment information.
3. The customer explains the delivery issue through chat.
4. Gemini-powered agent logic interprets the customer's message and identifies intent.
5. The decision engine produces a structured decision.
6. If additional information or confirmation is required, the agent continues the conversation.
7. Once the customer confirms, the recovery service validates the requested action.
8. The system applies recovery safeguards, persists the action, and performs the relevant TMS write-back.

## Engineering Considerations

- **Explicit confirmation:** Recovery actions requiring customer approval are not executed before confirmation.
- **Idempotency:** Repeated requests with the same idempotency key are protected against duplicate execution.
- **Business guardrails:** Invalid recovery attempts are rejected based on shipment state and eligibility.
- **Persistence:** Shipment and recovery activity is stored in PostgreSQL.
- **External integration:** TMS communication is separated into integration services.

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI | Google Gemini |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Integration | TMS Sandbox |
| Deployment | Vercel, Render |

## Testing

Run the backend tests:

```powershell
cd backend
uv run python -m pytest -q
```

The project has 26 passing backend tests.

## Deployment

- Frontend: Vercel
- Backend: Render
- Database: Neon PostgreSQL

## Current Status

- [x] Backend APIs and database
- [x] TMS integration and NDR synchronization
- [x] Gemini-powered agent conversation flow
- [x] Customer confirmation flow
- [x] Duplicate recovery-action protection
- [x] Operations dashboard
- [x] Production backend deployment
- [x] Production frontend deployment
- [x] Production customer-chat flow verified
- [x] Backend tests passing

---

**Dellivery NDR Rescue** â€” Turning failed deliveries into recovery opportunities.
