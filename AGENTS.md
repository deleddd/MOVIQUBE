# MOVIQUBE — AGENTS.md

Before implementing features, read `docs/MOVIQUBE_MASTER_SPECIFICATION.md`.

## Mandatory rules
1. Inspect repository and relevant docs before changes.
2. Implement working vertical slices, not disconnected mock screens.
3. No mock data in production flows.
4. Business rules and authorization belong on the backend.
5. Never claim an external integration works unless implemented and tested.
6. Never mark Published without user/provider confirmation.
7. Never mark Sold without explicit confirmation or trusted provider event.
8. Keep decision, listing, donation, disposal, packing and box statuses separate.
9. AI suggests; users confirm consequential decisions.
10. Do not invent item attributes, market prices, comparables or locations.
11. Do not delete source media before safe processing completion and recovery window.
12. Scope every user-owned resource to authorized project membership.
13. Add migrations, tests and docs for schema/behavior changes.
14. Never hide failing tests or claim tests passed without running them.
15. Report changed files, test commands/results, known gaps and blockers.

## Workflow
Read requirements → inspect code → plan → implement smallest complete vertical slice → add tests → run checks → update docs → report actual outcome.

## Definition of Done
Feature works with real persistence, validation, authorization, error/loading/empty states and passing relevant tests.
