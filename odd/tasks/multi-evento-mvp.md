# Feature: multi-evento MVP implementation

Objective: implement the MVP of `specs/002-multi-evento` (backend FastAPI + PostgreSQL, frontend Next.js) so it can be tested locally against Mercado Pago sandbox, and later switched to production credentials by configuration only.
Branch: `feature/multi-evento`. Delivery strategy: `ask-on-risk`. Test runners: `pytest` (backend, PostgreSQL 16 local), Vitest (frontend, installed by T109).
Source of truth: `specs/002-multi-evento/` (`spec.md`, `plan.md`, `data-model.md`, `contracts/contracts.md`, `tasks.md`, `decisions.md`). G-IMPL opened by owner decision on 2026-11-13 (`decisions.md` §5).

## Specs

- **S1** — "quiero que desarolles la ticketera". Scope: the MVP tasks of `tasks.md` phases 1, 2, 3, 4 (only T064), 6 and 8, with their acceptance criteria. Out of scope: T060–T063 (scanner, D-20), Phase 5 (promotions), T058 (blocked by D-06/B-08). Tasks blocked by an open owner decision (T043 by D-17, T044 by D-16, `issue_tickets`/`mark_refund_requested` by B-08/D-06, productive payment methods of T034 by D-18) are implemented with the documented safe behavior only.
- **S2** — "si hay errores en la logica de negocio que los corrijas". Any business-logic defect found in the SDD during implementation is fixed in the SDD and the code together and logged here. The R13 audit findings provided by the owner were verified as already fixed (R14-01..R14-23).
- **S3** — "que dejes la ticketera lista para probar". The platform runs locally end to end (create/publish event in the admin panel, buy, pay with Mercado Pago sandbox, receive webhook, issue tickets, view ticket/QR, admin review and buyers list) with a written local runbook and synthetic test data clearly marked as test data (no invented commercial data in migrations).
- **S4** — "si luego de eso anda la hago funcional cambiandole los datos de mercado pago y dejandola para poder usarla en la vida real". Switching to production is configuration only: environment variables, `APP_ENV` profiles and startup validation (FR-124, FR-125); no code change needed to swap Mercado Pago credentials.
- **Assumption A1** — PostgreSQL is a local portable PostgreSQL 16.4 (EDB binaries at `C:\Users\diego\.local\pg16`, data at `C:\Users\diego\.local\pgdata-fw`, port 54329, databases `fw_dev` and `fw_test`, trust auth, dev only). Docker is not installed on this machine.

## Tasks

| ID | Tasks (tasks.md) | Specs | Route | Status | Commit |
|---|---|---|---|---|---|
| U1 | Fase 1 foundations: T010, T011, T012, T013, T014, T016, T017, T018 | S1, S4 | delegated (context backstop) | done (235 tests green, 1 alembic head) | `0eb5efb` |
| U2 | Domain services and admin API: T019, T020, T021, T022, T023, T025, T024, T026, T027 | S1 | delegated (context backstop); Risk: item 2 (admin auth) | done (391 green) | `4e71514` |
| U3a | Purchase start, preference, webhook, verification, issuance, outbox, processor: T033–T040, T102 | S1, S3 | inline (subagent unavailable: API credit); Risk: items 1, 4 | done (422 green) | see git log |
| U3b | Reconciliation, resend, ticket view, payment status, reviews MVP, sweep, ticket correction, purchase integration: T041, T042, T045, T046 (backend), T048 (MVP), T049, T064, T047 | S1, S3 | delegated (context backstop); Risk: items 1, 4 | pending | — |
| V1 | Independent verifier over backend high-risk items (auth, payment state machine, capacity concurrency) after U4 | S1 | delegated verifier | pending | — |
| U4 | Reliability, multi-event, buyers backend: T050–T057, T059, T080, T082, T084, T086, T100, T103 | S1 | delegated (context backstop) | pending | — |
| U5 | Public frontend: T030, T031, T032, T045/T046 (frontend), T081 | S1, S3 | delegated (context backstop) | pending | — |
| U6 | Admin frontend and frontend suite: T101, T104–T109 | S1, S3 | delegated (context backstop) | pending | — |
| U7 | Local runbook, dev seed command, sandbox E2E checklist, production switch guide | S3, S4 | inline | pending | — |

## Log

- **L1** (2026-11-13, owner request, verbatim): "teniendo en cuenta la ultima auditoria de un agente mio acerca de las sdd de este proyecto: VEREDICTO NO FAVORABLE — no ejecutable sin adivinar. [...] quiero que desarolles la ticketera. Quiero que si hay errores en la logica de negocio que los corrijas y que dejes la ticketera lista para probar y si luego de eso anda la hago funcional cambiandole los datos de mercado pago y dejandola para poder usarla en la vida real."
- **L2** (2026-11-13): verified that all R13 findings in the owner's audit were already fixed as R14-01..R14-23 (`audit/T009-FINAL-RATIFICATION.md`); round 15 also ran. Open: R14-11, R15-10.
- **L3** (2026-11-13, owner decision): "Sí, abrir G-IMPL (Recomendado)". Recorded in `decisions.md` §5; baseline commit `3726f4b`.
- **L4** (2026-11-13): local PostgreSQL 16.4 with `unaccent` and `pg_trgm` available (A1). Python venv at `C:\Users\diego\.venvs\fw-multi`.
- **L5** (2026-11-13, U1): profiles are `local|test|staging|production` (FR-124; `development` is refused). Fixed SDD defect: `contracts.md:76` said `400 PAYMENT_EXPIRED`, table says 409 → unified to 409. Pending SDD doc fixes for U7: 405 `METHOD_NOT_ALLOWED` code missing in §1.3; document `ck_event_audit_log_event_required`, trigger `trg_tickets_event_matches_payment`, `created_at DEFAULT now()` in §3.7/§3.8; `data-model.md:152` outdated status note (adopted `VARCHAR(24)`+CHECK); CHECKs for `webhook_events.result` and `payment_events.source`; `MAX_TICKETS_PER_PURCHASE` in `operations.md` §2.2; stale `RESERVATION_TTL_MINUTES` notes (`operations.md:41`, `quickstart.md:57`); `data-model.md:189` wording "vuelve a `late_approved`". Compose needs `$$` escaping for `ADMIN_CREDENTIAL_HASH`.
- **L6** (2026-11-13, U2): added `POST/GET /v1/admin/events` (SDD gap: no create endpoint although the first event is loaded from the panel). Admin cookie always `Secure` (browsers accept it on `http://localhost`). CLIs: `python -m src.jobs.expire_reservations`, `python -m src.cli.hash_admin_password`. Pending SDD doc fixes for U7: §7.0 create/list; public `theme` keys; `If-Match` on sales/validation and missing-header code; `SALES_STATUS_CONFLICT` reasons; `scheduled → on_sale` is manual; audit actions `event.unpublish`/`event.create`/`event.capacity`. Rate limiting deferred to U4. One verifier (V1) will cover U2–U4 high-risk items at the end of the backend.
- **L7** (2026-11-25, U3a): implemented inline after the delegated worker failed (API credit). Purchase start, MP client (sandbox/prod chosen by token prefix), webhook (x-signature HMAC, dedupe, §4.9 order), provider processing (§3.3.2 table, review flags as objects), issuance, outbox, public status (error derived from `last_attempt_at`), ticket view/QR. Clarifications: `refunded_amount` stores the provider cumulative refund; notifications about a different provider payment never change the purchase except a second `approved` (DUPLICATE_CHARGE); test emails use `example.com` because `email_validator` rejects `.invalid`. Next: U3b.
