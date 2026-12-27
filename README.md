# Dellivery NDR Rescue

An AI-powered delivery recovery platform that helps D2C brands reduce Return-to-Origin (RTO) losses by recovering failed deliveries through conversational AI and automated recovery workflows.

## Live Demo

- **Frontend:** https://dellivery-ndr-frontend-three.vercel.app/
- **Backend API:** https://dellivery-ndr-api-djhw.onrender.com
- **API Documentation:** https://dellivery-ndr-api-djhw.onrender.com/docs

## The Problem

Failed delivery attempts create avoidable costs for D2C businesses. Customers may be unavailable, unreachable, or unable to receive their orders.

Dellivery NDR Rescue transforms delivery exceptions into recovery opportunities by connecting TMS-generated Non-Delivery Reports (NDRs) with an AI-assisted customer conversation and controlled recovery workflows.

The platform helps customers communicate their preferences, provide missing information, and confirm recovery actions while giving operations teams visibility into shipment and recovery activity.

## Key Features

- **TMS Integration:** Fetch shipment information and NDR events from the TMS sandbox.
- **NDR Ingestion and Synchronization:** Ingest and synchronize NDR records, including paginated retrieval.
- **Conversational AI:** Gemini-powered customer interaction and intent classification.
- **Structured Decision Engine:** Convert classified customer intent into deterministic workflow decisions.
- **Reattempt Scheduling:** Collect requested delivery dates and slots before asking for confirmation.
- **Address Correction:** Collect address, landmark, city and pincode in chat, or use the recovery API, with pincode serviceability validation.
- **Explicit Customer Confirmation:** Require confirmation before executing a reattempt or address update from chat.
- **Recovery Safeguards:** Idempotency, duplicate-action protection, shipment eligibility checks, and failure-state handling.
- **Persistent Data:** Store shipments, NDR events, conversations, messages, and recovery actions in PostgreSQL.
- **Operations Dashboard:** Monitor shipment and recovery metrics.
- **Customer Interface:** React and TypeScript-based shipment lookup and conversational chat experience.

## System Architecture

```mermaid
flowchart LR
    TMS[(TMS Sandbox)] -->|NDR sync| API[FastAPI Backend]
    C[React Frontend] -->|HTTP API| API
    API --> AI[Gemini intent classification]
    AI --> D[Decision Engine]
    D --> Y{Customer confirms?}
    Y -->|Yes| R[Recovery Service]
    R -->|Eligibility and idempotency checks| TMS
    R --> DB[(PostgreSQL)]
    DB --> O[Operations Dashboard]
```

## AI Agent Workflow

1. The customer looks up a shipment using its brand and AWB.
2. The backend retrieves the shipment information.
3. The customer describes their delivery issue through the chat interface.
4. Gemini interprets the message and identifies the customer's intent.
5. The decision engine evaluates the structured intent and determines the next workflow step.
6. If information is missing, the agent asks a follow-up question.
7. For a reattempt or address update, the agent presents the proposed change and requests explicit confirmation.
8. The recovery service validates shipment eligibility and requested details.
9. Idempotency safeguards prevent duplicate recovery execution.
10. The system persists the recovery outcome and communicates with the TMS.
11. Recovery activity is reflected in the operations dashboard.

## Example Conversation

| Who | Message |
|---|---|
| Customer | Please deliver it tomorrow evening |
| Agent | Would you like us to schedule delivery for *(date)*, evening? |
| Customer | Yes, confirm |
| Agent | Confirms the reattempt once the TMS accepts it |

## Recovery Workflows

### Delivery Reattempt

- Collect the customer's requested delivery date and time slot.
- Present the proposed schedule for confirmation.
- Validate the schedule: today to 3 days ahead, not Sunday, morning, afternoon or evening.
- Execute the recovery request after confirmation.
- Protect against duplicate scheduling requests.

### Address Update

- Collect address, landmark, city and pincode in chat, asking for anything missing.
- Show the full address and request explicit confirmation.
- Check pincode serviceability through the TMS integration after confirmation.
- Execute the update and protect against duplicate requests.

## Engineering Considerations

- **Separation of AI and business logic:** Gemini handles language understanding and intent classification; deterministic backend logic controls workflow decisions and recovery execution.
- **Explicit confirmation:** Chat recovery actions require customer approval.
- **Idempotency:** Repeated requests with the same idempotency key are protected against duplicate execution.
- **Eligibility validation:** Recovery actions are checked against shipment state and business rules.
- **Ambiguous response handling:** Unclear customer replies do not automatically authorize pending recovery actions.
- **Failure-state management:** Recovery execution distinguishes successful, failed, pending, and uncertain outcomes.
- **Timeout handling:** Potentially uncertain external operations are marked for reconciliation rather than blindly retried.
- **Persistence:** Shipment, conversation, and recovery activity is stored in PostgreSQL.
- **External integration:** TMS communication is separated into dedicated integration services.

## Known Limitations

- Customer, recovery and NDR endpoints have no authentication, so anyone with a brand and AWB can change a delivery.
- The date picker offers only the afternoon slot; other slots can be typed in chat.
- Date and slot rules are checked only after the customer confirms.
- A day and slot given in separate messages may not be combined.
- Tracking questions get an acknowledgement but no live status.
- Support handoffs are messages only; there is no support queue.

## Tech Stack

| Layer | Technologies |
|---|---|
| Frontend | React, TypeScript, Vite |
| Backend | Python, FastAPI |
| AI | Google Gemini |
| Database | PostgreSQL, Neon |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| HTTP Integration | HTTPX |
| Validation | Pydantic |
| Integration | TMS Sandbox |
| Deployment | Vercel, Render |

## Testing

The backend includes automated tests covering:

- Agent conversation and confirmation handling.
- TMS recovery requests.
- Recovery API endpoints.
- Recovery service success and duplicate-action protection.
- Shipment retrieval.
- Decision-engine and orchestrator behavior.

**Latest regression result: 51 passed.**

```powershell
cd backend
uv run python -m pytest tests -q
```

## Deployment

- **Frontend:** Vercel
- **Backend:** Render
- **Database:** Neon PostgreSQL

## Current Status

- [x] Backend APIs and database models
- [x] TMS integration and NDR synchronization
- [x] Shipment retrieval
- [x] Gemini-powered agent conversation flow
- [x] Structured intent classification and decision engine
- [x] Delivery reattempt workflow
- [x] Address correction API
- [x] Address update from chat
- [x] Customer confirmation flow
- [x] Pincode validation and serviceability checks
- [x] Idempotency and duplicate recovery-action protection
- [x] Recovery failure-state handling
- [x] Operations dashboard
- [x] Production backend deployment
- [x] Production frontend deployment
- [x] Automated backend regression tests

---

**Dellivery NDR Rescue** — Turning failed deliveries into recovery opportunities.