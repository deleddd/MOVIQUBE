# MOVIQUBE — MASTER PRODUCT & TECHNICAL SPECIFICATION
Version 1.0 · 18 December 2026<br>
Purpose: primary implementation handoff for Codex.

> This is a consolidated baseline. It distinguishes confirmed decisions, provisional recommendations and open questions. Codex must not silently turn assumptions into facts.

# 0. Instructions for Codex

Build a real, maintainable iOS-first application, not a collection of disconnected mock screens. Implement small, complete vertical slices connected to persistent data and tests.

Mandatory rules:
1. Inspect repository and read this specification before changes.
2. Do not generate every screen as a placeholder before core flows work.
3. Keep business rules and authorization on the backend.
4. Never use mock data in production flows.
5. Never claim an external integration works unless implemented and tested against the provider.
6. Never mark a listing Published without user confirmation or verified provider response.
7. Never mark an item Sold without explicit user confirmation or trusted provider event.
8. Keep decision, listing, donation, disposal, packing and box lifecycles separate.
9. AI suggests; user confirms consequential decisions.
10. Never invent item attributes, market comparables, prices or locations.
11. Never delete source video before processing results are durably saved and retry/recovery conditions are satisfied.
12. Enforce project ownership for every server-side resource.
13. Add migrations, validation, tests and docs for schema/behavior changes.
14. Report actual changed files, commands/tests, failures, limitations and blockers. Never hide failing tests.

Definition of Done: feature behavior works, uses real persistence, has validation/authorization/loading/empty/error states, relevant tests pass, docs are updated and limitations are reported.

Per-task workflow: read docs → inspect code → short plan → implement smallest complete vertical slice → add tests → run checks → update docs → report actual outcome.

# 1. Product Vision

MOVIQUBE is an AI-assisted moving and home inventory assistant. It organizes the journey from scanning a home to sorting belongings, preparing listings, packing, moving, unpacking and retaining a searchable home inventory.

Primary job-to-be-done:
“When I move, I want to quickly organize my belongings and control the process so I spend less time and energy dealing with chaos before, during and after the move.”

Lifecycle:
1. Discover — scan rooms and create inventory.
2. Decide — Keep / Sell / Donate / Discard.
3. Take Action — prepare listings, donations and disposal.
4. Pack — assign Keep items to boxes and create QR labels.
5. Move — track loading and delivery.
6. Settle In — unpack and assign items to new places.
7. Home Inventory — retain and search inventory after the move.

Principles:
- AI suggests; user confirms.
- No false certainty or fabricated data.
- A physical item differs from observations of it in media.
- Each lifecycle has its own status.
- Users can correct AI output.
- App remains useful after the move.
- Offline operation matters on moving day.
- Do not require a full marketplace for MVP.

# 2. Decisions and Open Questions

## Confirmed decisions
- Initial platform: iOS-first.
- Visual direction: Swiss Tech, minimalist, clear hierarchy.
- Room capture supports both Video Scan and Photo Scan.
- A room can have multiple capture sessions.
- Progressive Review and Final Review are both required but serve different purposes.
- Progressive Review checks capture quality/coverage, not final item approval.
- Final Review is where proposed items are confirmed/corrected.
- Source video is intended to be temporary.
- Video deletion only after successful processing, durable result persistence and recovery/retry requirements are satisfied.
- Low-confidence AI results must not silently become confirmed items.
- Manual add/edit/delete/merge/split/change quantity/mark unknown/reassign room are required.
- Sell, Donate and Discard launch real workflows, not just label changes.
- Publication is not successful without confirmation.
- Box lifecycle is separate from item lifecycle.
- Loading, delivery and unpacking are distinct.
- MVP must not depend on full marketplace integration.

## Provisional recommendations
- iOS: SwiftUI.
- Backend: Python + FastAPI.
- Database: PostgreSQL.
- REST API `/api/v1`.
- Background processing via queue/workers.
- Local-first/offline-safe client data.
- S3-compatible media storage.
- Feature-based iOS architecture and modular backend.
- Single repository for iOS, backend, AI, infrastructure and docs.
- Free / Pro / one-time Moving Pack monetization hypotheses.

## Open questions
- Video retention duration and retry window.
- Photo retention policy.
- Cloud, database, AI and hosting providers.
- Authentication provider and account deletion/export.
- Marketplace data access/legal/API permissions by country.
- Accessible completed-sales data vs active listings.
- Exact AI models and per-scan cost.
- Multi-user project roles.
- Subscription price and feature limits.
- Supported launch countries/languages.
- Rules for changing decisions after packing or after completed sale/donation/disposal.

Do not invent answers. Surface these questions before making irreversible decisions.

# 3. MVP Scope

MVP:
- Onboarding, authentication, profile.
- Move Project, move date, homes and rooms.
- Inventory CRUD, search and filters.
- Video/photo capture sessions.
- Media upload and processing status.
- AI object proposals and Final Review.
- Manual correction and duplicate handling.
- Keep / Sell / Donate / Discard.
- Listing Studio with draft generation and manual editing.
- AI-assisted pricing architecture; show insufficient data if trustworthy comparables are unavailable.
- Donation and disposal records.
- Manual packing and AI-assisted Smart Packing proposals.
- Box management and QR labels.
- Move Plan and editable tasks.
- Moving Day: loading and delivery.
- Unpacking workflow.
- Basic offline-safe updates and sync strategy.
- Settings, privacy, media management and Home Inventory mode.

Not required for first release:
- Full resale marketplace.
- Guaranteed direct publishing to OLX, Facebook Marketplace or Allegro Lokalnie.
- Full 3D home reconstruction.
- Guaranteed recognition of every object.
- Automatic sell/donate/discard decisions.
- Complex 3D planner or AR overlay.

Priority:
- P0: projects/rooms, inventory, scanning foundation, AI review, decisions, Listing Studio draft, boxes/QR, loading/delivery/unpacking, essential offline safety.
- P1: market comparables, price recommendations, platform-specific listing variants, donation discovery, Smart Packing.
- P2: marketplace integrations, advanced analytics, predictive recommendations.

# 4. Information Architecture

Proposed primary navigation:
1. Home — moving assistant, next action, progress and urgent tasks.
2. Inventory — complete catalog and item details.
3. Actions — Sell, Donate, Discard and My Listings.
4. Boxes — packing, QR, loading, delivery and unpacking.

Scanning is launched from Home/room flows. Move Plan is accessible from Home and as a detail screen. Search is globally accessible. AI Assistant is contextual, not necessarily a separate tab. Validate navigation with usability testing.

Screen map:
- Onboarding: Welcome, Sign in/Register, Permissions, Create Move, Move Details, Home Setup, Move Overview.
- Home: Dashboard, Move Progress, Next Action, Quick Actions, Notifications, Move Plan.
- Scan: Scan Overview, Room Selection, Room Overview, Capture Method, Video Capture, Photo Capture, Progressive Review, Processing, Processing Error, Final Review, Item Edit, Room Saved.
- Inventory: Overview, Item Details, Add/Edit Item, Filters, Categories, Room Inventory, Sorting Queue, Sorting Decision, Bulk Sorting, Sorting Summary.
- Actions/Sell: Action Center, My Listings, Listing Studio, Item Review, Market Analysis, Listing Editor, Preview, Publish Handoff/Confirmation, Sales Detail.
- Donate/Discard: Donation Manager, Donation Handover, Disposal Assistant, Disposal Detail.
- Boxes: Overview, Details, Create/Edit, Smart Packing, Packing Review, Add/Move Items, QR Preview, Print Labels, QR Scanner.
- Move operations: Move Plan, Task Details, Timeline, Moving Day, Loading Checklist, Delivery Checklist, Old Home Checklist, New Home Setup, Unpacking Overview, Room/Box Unpacking, Item Destination.
- Search/Settings: Search, Results, AI Search, Account, Privacy, AI Preferences, Notifications, Storage & Media, Help.

65+ states/screens may exist, but reuse layouts and components. Do not create 65 unrelated implementations.

# 5. Core User Journeys

## First launch
Welcome → register/sign in → explain permissions at point of use → create project → optional move date → add homes/rooms → show first action. Do not block if move date is unknown. Allow manual inventory without scanning.

## Scan a room
Select project/room → choose video or photo (both can be combined) → capture with pause/resume → upload/retry → Progressive Review quality feedback → asynchronous processing → Final Review → confirm/edit/reject/merge/split → persist confirmed items → safe temporary-video cleanup.

## Sort an item
Choose exactly one current decision: Keep, Sell, Donate or Discard. Each launches its own workflow. Changing decisions later requires validation, confirmation and history.

## Sell
Select item → review photos/attributes → market analysis if reliable data exists → price range/confidence/source limitations → generate title/description/specs → user edits/approves → choose marketplace format → preview → save Draft or external handoff → track status. Mark Published only after confirmation/provider response.

## Donate
Select items → confirm condition/photos → choose organization/direct giveaway/collection → record recipient/date/handover → Pending → Arranged → Donated. Mark complete only after handover confirmation. Organization discovery must use verified sources.

## Discard
Identify waste category → determine allowed route from current location and official rules → record method/facility/date → Pending → Arranged → Disposed. Do not invent hazardous waste/electronics guidance.

## Keep and pack
Keep item eligible for packing → choose box or accept Smart Packing proposal → check compatibility and duplicate assignment → user confirms → update item/box state → user confirms physically packed.

## Moving day and after
Loading, delivery and unpacking are separate. After move, archive move-specific tasks but retain inventory and history; transition to Home Inventory mode.

# 6. Home and NextActionService

Home must answer: what should I do next, why, what blocks progress and what is complete? It is not a grid of unrelated shortcuts.

Implement deterministic, testable backend rules. AI may explain recommendations but must not be sole authority for project state.

Candidate priority:
1. Resume interrupted capture/upload.
2. Review pending AI proposals.
3. Scan rooms not yet covered.
4. Sort items with no decision.
5. Prepare Sell/Donate/Discard.
6. Pack Keep items not assigned to a box.
7. Complete boxes in progress.
8. Load packed boxes.
9. Confirm delivery.
10. Unpack delivered boxes.
11. Complete remaining move tasks.
12. Offer project completion/Home Inventory transition.

Priority must account for move date, dependencies, overdue tasks, preferences and blockers. Do not recommend impossible or irrelevant actions.

Example:
```json
{
  "next_action": {
    "type": "scan_room",
    "title": "Scan your kitchen",
    "description": "Your kitchen inventory is not complete.",
    "target_id": "room_uuid",
    "priority": 1,
    "reason_code": "ROOM_NOT_SCANNED"
  }
}
```

# 7. AI Room Scanning

Capture:
- Support Video Scan and Photo Scan.
- A room may have multiple CaptureSessions.
- Pause/resume is supported.
- Do not force a strict circular path.
- Closed cupboards/drawers require separate capture.
- Photo retention is separate from video retention.
- Video is temporary but cannot be deleted until results are durable and retry/recovery window ends.

Guidance:
- Start with room overview.
- Show larger objects.
- Move closer to small objects.
- Capture labels/model plates where useful.
- Open cupboards/drawers to inventory contents.
- Take extra photos for unclear/occluded objects.

Progressive Review checks capture quality/coverage: too dark, blurry, camera too fast, occlusion, insufficient detail, repeated area, need closer photo. It is not final item approval. Do not claim complete room coverage without evidence.

Pipeline:
1. Validate media/permissions.
2. Register/upload media.
3. Extract frames and metadata.
4. Assess media quality.
5. Detect objects.
6. Classify objects.
7. OCR labels/text when relevant.
8. Extract attributes with uncertainty.
9. Match observations across frames/media.
10. Detect possible duplicates.
11. Create proposed records.
12. User Final Review.
13. Persist confirmed inventory.
14. Clean temporary media only when eligible.

Processing must be asynchronous with durable job state, retries, timeout handling and idempotency.

Final Review displays candidate name/category, source/crop, confidence/quality indicator, uncertain attributes, source media/session and review status. Actions: Confirm, Edit, Reject, Merge, Split, Change quantity, Mark unknown, Reassign room.

Store observations separately from physical InventoryItem records. One physical item may have multiple observations. Similar-looking objects must not be automatically merged.

Suggested processing states: created, uploading, queued, processing, partial, review_required, completed, failed, retrying, cleanup_pending, cleaned.

# 8. Inventory and Item Lifecycle

Suggested item fields:
- id UUID, project_id, room_id nullable
- name, normalized_name, category
- brand/model nullable
- condition nullable
- material/color/dimensions nullable with source/uncertainty
- quantity, notes, decision
- created_source (manual/AI/import)
- created_at, updated_at, version, deleted_at

Separate lifecycle fields:
- `decision`: KEEP / SELL / DONATE / DISCARD
- `listing_status`: DRAFT / READY / PUBLISHING / PUBLISHED / RESERVED / SOLD / CANCELLED / EXPIRED
- `donation_status`: PENDING / ARRANGED / DONATED
- `disposal_status`: PENDING / ARRANGED / DISPOSED
- `packing_status`: NOT_PACKED / IN_PROGRESS / PACKED / LOADED / DELIVERED / UNPACKED
- Box and MoveTask have independent lifecycles.

Packing applies only to Keep items. Non-Keep items must not be packed as part of the move.

Every decision change validates linked records, asks confirmation when consequential, records actor/time/old/new/reason and updates move eligibility without erasing history.

Examples:
- Sold item cannot be packed.
- A Keep item assigned to a box cannot silently become Sold; resolve/unassign first.
- Sell → Keep preserves listing history and explicitly cancels/archives active listing as appropriate.
- Do not silently delete donation/disposal history when decision changes.

# 9. Sell, Listing Studio and Pricing

Listing Studio:
1. Select inventory item.
2. Review real photos.
3. Review/edit title, brand/model, condition, material, color, dimensions and features.
4. Run pricing analysis if available.
5. Generate title, description and structured attributes.
6. User edits and approves.
7. Choose marketplace.
8. Create platform-specific variant if supported.
9. Preview.
10. Save Draft or external handoff/publish integration.
11. Track lifecycle in My Listings.

Potential platforms discussed: OLX, Facebook Marketplace, Allegro Lokalnie. They are research targets, not confirmed integrations. Do not scrape/automate contrary to terms. Check official provider docs and permissions. If direct publishing is unavailable, provide copy/export/deep-link handoff and require user confirmation.

Listing states: Draft, Ready, Publishing, Published, Reserved, Sold, Cancelled, Expired. Published requires confirmation. Sold requires explicit confirmation or trusted provider event. Track per-platform state in ListingVariant.

Pricing is a separate evidence-based service, not an LLM guessing a number.

Inputs: category, brand/model, condition, age if known, region/country, currency, dimensions/specs, photos, strategy (balanced/quick_sale/higher_asking).

Evidence hierarchy:
1. Verified completed sales, if legitimately accessible.
2. Active comparable listings (competition, not proof of sale).
3. Marketplace estimates, if available.
4. Internal historical outcomes only with appropriate permission/privacy safeguards.

Clearly distinguish completed sales from active listings.

Output: recommended asking price, quick-sale price, higher asking price, currency, analysis timestamp, comparable count, source types, confidence, assumptions and limitations.

If data is insufficient, say so and request more information. Never invent comparables or present demo values as real valuation.

Confidence: High (close, sufficient evidence), Medium (partial match/mixed evidence), Low (weak evidence; request details), Insufficient (no reliable evidence).

Conceptual formula only:
`recommended_price = market_reference × condition_adjustment × demand_adjustment`
Calibrate with real outcomes and avoid double-counting factors.

Entities: Listing, ListingVariant, PriceHistory, MarketComparable. Use decimal-safe money storage and ISO currency.

# 10. Donate and Discard

Donate:
- Select items, confirm condition/photos.
- Choose organization, direct giveaway or collection.
- Record recipient, date and handover details.
- Pending → Arranged → Donated.
- Completion requires user confirmation.

Discard:
- Identify waste category: household, electronics, bulky furniture, textiles, hazardous materials, etc.
- Determine permitted route using current official local rules.
- Record method/facility/service/date.
- Pending → Arranged → Disposed.
- Never invent hazardous waste instructions.

# 11. Boxes, QR and Smart Packing

Box fields: id, project_id, human-readable code (BOX-001), destination room, optional size/max weight, fragile flag, notes, status, version, timestamps.

Lifecycle: EMPTY → IN_PROGRESS → PACKED → LOADED → DELIVERED → UNPACKED. Packed requires user confirmation. Loaded is not Delivered; Delivered is not Unpacked.

Use BoxItem join entity with assignment history. An item can have only one active box assignment. Moving it between boxes is an explicit transaction and leaves history.

QR contains stable opaque ID/deep link, not mutable contents. Scanning opens the authorized current box record. Contents update without reprinting. Support label printing and PDF export. QR must not expose contents to unauthorized users.

Smart Packing considers destination room, compatibility, fragility and approximate weight/volume only when known or explicitly estimated. AI suggestions require user confirmation. Never invent exact dimensions/weight.

# 12. Move Plan, Moving Day and Unpacking

Move Plan derives tasks from move date, rooms, inventory decisions, boxes and dependencies. Tasks are editable; reminders configurable; priorities adapt to deadlines/blockers; completion is auditable.

Moving Day separates:
- Loading checklist.
- Delivery checklist.
- Old-home final inspection.

Old-home checklist may include cupboards, drawers, kitchen, bathroom, balcony, storage and hallway; make configurable.

Delivery: confirm boxes/items, record missing/damaged exceptions, record who/when. Never mark Delivered solely because Loaded.

Unpacking supports partial unpacking, item-level progress and final room/location assignment. A box remains in progress until contents are handled or explicitly marked unresolved. Preserve location history.

# 13. Search

Standard search: item name, category, room, box, decision/status, brand/model.

AI Search accepts natural language but answers only from stored data. If location is unknown, say so. Never hallucinate a box or room.

# 14. Offline and Sync

Requirements:
- Local cache for essential project/inventory/box data.
- Queue local mutations.
- Show sync state.
- Retry safely after connectivity returns.
- QR lookup works offline when box data is cached.
- Handle concurrent edits.

Each operation includes operation_id UUID, entity_type, entity_id, action, base_version, created_at and payload. Use idempotency keys.

Do not apply Last Write Wins to every field. Validate lifecycle transitions server-side. On conflict return current server state and allow user resolution.

# 15. Technical Architecture

Provisional stack:
- iOS: SwiftUI.
- Local persistence: SwiftData or SQLite, decide after offline prototype.
- Backend: Python + FastAPI.
- Database: PostgreSQL.
- Media: S3-compatible storage.
- Background jobs: queue + workers (Redis-backed is one option).
- Notifications: APNs.
- Analytics: PostHog or equivalent subject to privacy review.
- AI: modular vision/OCR/LLM behind provider-independent interfaces.

Architecture:
- Modular monolith is acceptable for MVP; avoid premature microservices.
- AI processing asynchronous.
- Business rules and authorization server-side.
- Provider adapters isolate external APIs.
- API-driven replaceable iOS client.
- Schema migrations.
- Structured logs without sensitive media content.
- Explicit retention/deletion jobs.

Suggested repository:
```text
MOVIQUBE/
  apps/ios/MOVIQUBE/
    App/
    Core/Networking/
    Core/Database/
    Core/DesignSystem/
    Core/Navigation/
    Features/Onboarding/
    Features/Home/
    Features/Inventory/
    Features/Scanning/
    Features/Actions/
    Features/Listings/
    Features/Boxes/
    Features/MovingDay/
    Features/Settings/
  apps/ios/MOVIQUBETests/
  backend/app/{api,core,models,schemas,services,repositories,workers}/
  backend/migrations/
  backend/tests/
  ai/{scanning,recognition,deduplication,pricing,listing_generation,smart_packing}/
  infrastructure/{docker,deployment}/
  docs/{product,ux,architecture,api,database,testing,codex}/
  scripts/
  docker-compose.yml
  .env.example
  README.md
  AGENTS.md
```
Create directories incrementally; avoid a large empty scaffold.

# 16. Data Model and ERD

Core entities:
User, MoveProject, Home, Room, CaptureSession, MediaAsset, AIProcessingJob, ItemProposal, InventoryItem, ItemObservation, Listing, ListingVariant, MarketComparable, PriceHistory, DonationRecord, DisposalRecord, Box, BoxItem, MoveTask, MoveEvent, AuditEvent, SyncOperation.

Relationships:
- User owns projects.
- Project contains homes, inventory, boxes, tasks and events.
- Home contains rooms.
- Room has multiple capture sessions.
- Session contains media and AI jobs.
- AI job creates proposals.
- Confirmed InventoryItem has multiple observations.
- Item may have listing/donation/disposal records over time.
- Listing has platform variants and price history.
- Box contains items through BoxItem.
- Project has move tasks and event history.

ERD:
```mermaid
erDiagram
  USER ||--o{ MOVE_PROJECT : owns
  MOVE_PROJECT ||--o{ HOME : contains
  HOME ||--o{ ROOM : contains
  ROOM ||--o{ CAPTURE_SESSION : scanned_in
  CAPTURE_SESSION ||--o{ MEDIA_ASSET : contains
  CAPTURE_SESSION ||--o{ AI_PROCESSING_JOB : creates
  AI_PROCESSING_JOB ||--o{ ITEM_PROPOSAL : produces
  MOVE_PROJECT ||--o{ INVENTORY_ITEM : contains
  ROOM ||--o{ INVENTORY_ITEM : located_in
  INVENTORY_ITEM ||--o{ ITEM_OBSERVATION : has
  INVENTORY_ITEM ||--o{ LISTING : may_have
  LISTING ||--o{ LISTING_VARIANT : has
  LISTING ||--o{ PRICE_HISTORY : tracks
  INVENTORY_ITEM ||--o{ DONATION_RECORD : may_have
  INVENTORY_ITEM ||--o{ DISPOSAL_RECORD : may_have
  MOVE_PROJECT ||--o{ BOX : contains
  BOX ||--o{ BOX_ITEM : contains
  INVENTORY_ITEM ||--o{ BOX_ITEM : assigned
  MOVE_PROJECT ||--o{ MOVE_TASK : has
  MOVE_PROJECT ||--o{ MOVE_EVENT : records
```

Database rules:
- UUID primary keys and foreign keys.
- Index project-scoped queries.
- Enforce resource ownership.
- Soft-delete where history matters.
- Optimistic versioning.
- DECIMAL/NUMERIC + ISO currency.
- Store timestamps UTC; retain project timezone for display/scheduling.
- Independent lifecycle fields.
- Constraint: one active box assignment per item.
- Unique idempotency keys for sync operations.

# 17. API Endpoint Map

Base: `/api/v1`. Auth required except public auth endpoints. Define exact schemas, auth scopes, pagination, errors, idempotency and transaction boundaries before implementation.

Auth/user:
- POST `/auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout`
- GET/PATCH `/users/me`

Projects/rooms:
- POST/GET `/projects`
- GET/PATCH `/projects/{project_id}`
- POST `/projects/{project_id}/homes`
- POST `/homes/{home_id}/rooms`
- GET `/projects/{project_id}/rooms`

Scanning:
- POST `/rooms/{room_id}/sessions`
- GET `/sessions/{session_id}`
- POST `/sessions/{session_id}/media`
- POST `/sessions/{session_id}/process`
- GET `/jobs/{job_id}`
- GET `/sessions/{session_id}/proposals`
- POST `/sessions/{session_id}/review`
- POST `/sessions/{session_id}/retry`

Inventory:
- GET/POST `/projects/{project_id}/items`
- GET/PATCH/DELETE `/items/{item_id}`
- POST `/items/{item_id}/decision`
- POST `/items/merge`
- POST `/items/split`

Pricing/listings:
- POST `/items/{item_id}/pricing-analysis`
- GET `/pricing-analyses/{analysis_id}`
- POST `/items/{item_id}/listings`
- GET `/projects/{project_id}/listings`
- PATCH `/listings/{listing_id}`
- POST `/listings/{listing_id}/variants`
- POST `/listings/{listing_id}/mark-reserved`
- POST `/listings/{listing_id}/mark-sold`
- POST `/listings/{listing_id}/cancel`

Donation/disposal:
- POST `/items/{item_id}/donation-records`
- PATCH `/donation-records/{record_id}`
- POST `/donation-records/{record_id}/confirm-handover`
- POST `/items/{item_id}/disposal-records`
- PATCH `/disposal-records/{record_id}`
- POST `/disposal-records/{record_id}/confirm-disposal`

Boxes/moving:
- POST/GET `/projects/{project_id}/boxes`
- GET/PATCH `/boxes/{box_id}`
- POST `/boxes/{box_id}/items`
- DELETE `/boxes/{box_id}/items/{item_id}`
- GET `/boxes/{box_id}/qr`
- POST `/boxes/{box_id}/events`
- GET `/projects/{project_id}/move-plan`
- POST `/projects/{project_id}/tasks`
- PATCH `/tasks/{task_id}`
- POST `/projects/{project_id}/move-events`

Sync/dashboard:
- POST `/sync/operations`
- GET `/sync/status`
- GET `/projects/{project_id}/next-action`
- GET `/projects/{project_id}/dashboard`

# 18. Example API Contracts

Create project:
```json
{
  "name": "Apartment Move",
  "move_date": "2027-02-15",
  "currency": "PLN",
  "locale": "pl-PL",
  "timezone": "Europe/Warsaw"
}
```

Start processing:
```json
{
  "media_ids": ["media_uuid_1", "media_uuid_2"],
  "processing_options": {
    "detect_objects": true,
    "detect_text": true,
    "deduplicate": true
  }
}
```
Return a job ID and queued status; do not hold HTTP request open for full AI processing.

AI proposal:
```json
{
  "proposal_id": "proposal_uuid",
  "name": "Desk",
  "category": "Furniture",
  "brand": null,
  "model": null,
  "quantity": 1,
  "confidence": 0.87,
  "review_status": "pending",
  "observations": [
    {"media_id": "media_uuid_1", "timestamp_ms": 12000}
  ],
  "uncertainties": ["Brand not identified"]
}
```
Confidence is model output and must be calibrated; do not describe it as a guaranteed probability.

Pricing response:
```json
{
  "analysis_id": "pricing_uuid",
  "recommended_price": "450.00",
  "quick_sale_price": "350.00",
  "higher_asking_price": "500.00",
  "currency": "PLN",
  "confidence": "medium",
  "comparable_count": 8,
  "data_limitations": [
    "Some comparables are active listings",
    "Exact model match not confirmed"
  ]
}
```
Amounts are illustrative, not a real market valuation.

# 19. Security, Privacy and Media

Treat photos of homes and possessions as sensitive personal data.
- Enforce authorization on every resource.
- Use short-lived signed media URLs.
- Encrypt data in transit and at rest using provider controls.
- Store tokens securely on device.
- Do not log image contents, tokens or sensitive item details.
- Provide project export/deletion.
- Define separate video and photo retention.
- Do not use user media for model training without valid legal basis and appropriate choice/consent.
- Delete temporary video only after durable processing and recovery window.
- Log media deletion/cleanup outcomes.
- Review applicable privacy requirements before launch.

# 20. Monetization Hypothesis

Do not lock prices before cost and demand validation.

Free hypothesis:
- Project, rooms, manual inventory, basic search.
- Limited AI scan allowance.
- Manual packing/QR.
- Basic Move Plan.
- Access to inventory after move.

Pro hypothesis:
- Higher AI scan allowance.
- AI Listing Studio and Pricing when reliable data exists.
- Smart Packing, AI Search.
- Advanced exports and analytics.
- More advanced project management.

One-time Moving Pack is a hypothesis for users who want premium tools for one move without recurring subscription. Validate demand and AI/storage cost.

# 21. Testing and Acceptance Criteria

Test layers:
- Backend unit tests for business rules.
- API integration tests with test database.
- Migration tests.
- Authorization/ownership tests.
- iOS ViewModel/state tests.
- UI tests for critical flows.
- Offline/sync tests.
- AI contract tests with deterministic fixtures.
- Manual device tests for camera, permissions and QR.

Scanning:
- Create/pause/resume capture session.
- Add photo/video.
- Upload retry works.
- Processing asynchronous.
- Proposals not inventory until review.
- Low confidence visible.
- User can correct/merge/split/reject.
- Reprocessing avoids unintended duplicates.
- Media not cleaned prematurely.

Inventory:
- Persists after restart.
- Search/filter work on persisted data.
- Add/edit/delete with history.
- Project and room association correct.
- Decision and packing independent.
- Ownership enforced.

Selling:
- Sell opens Listing Studio.
- Generated content editable.
- Price shows currency, timestamp, confidence and limitations.
- Insufficient evidence does not produce fabricated exact price.
- Draft is not Published.
- Sold requires confirmation.
- Sold item excluded from active moving flow.

Donate/discard:
- Recipient/method/date can be recorded.
- Status changes require confirmation.
- Completion auditable.
- Local guidance sourced, not invented.

Boxes:
- Unique ID.
- QR opens correct authorized box.
- One active box assignment per item.
- Contents update when item moves.
- Packed requires confirmation.
- Loaded/Delivered/Unpacked distinct.

Offline:
- Local changes survive restart.
- Retries idempotent.
- Conflicts detected.
- Pending sync visible.
- Invalid transitions rejected or explicitly resolved.

# 22. Error and Empty States

Every feature must handle Loading, Empty, Error, Offline, Permission Denied, Partial Success, Retry, Conflict, Unauthorized and Deleted/Unavailable resource.

Examples:
- No rooms: prompt to add first room.
- No inventory: offer manual add or scan.
- No pricing evidence: explain why no reliable price is available.
- Upload interrupted: preserve session and retry.
- AI partial result: show saved proposals and retry remaining media.
- QR not found: manual code entry and explain cache/offline state.
- Sync conflict: show current server state and required action.
- External listing handoff: never imply publication succeeded.

# 23. Codex Implementation Roadmap

Phase 0 — Foundation:
Inspect environment/toolchain, establish minimal structure, README/AGENTS/env template, formatting/lint/type checks/CI, Docker local backend/database, health endpoint and smoke test.
Exit: backend starts, DB connects, tests run.

Phase 1 — Authentication and Project:
User/auth, project CRUD, homes/rooms, ownership tests.
Exit: user creates project and rooms, can only access own data.

Phase 2 — Inventory:
Schema/migrations, CRUD API, iOS list/detail/create/edit, search/filter, persistence/tests.
Exit: real inventory survives app restart.

Phase 3 — Decisions:
Decision transitions, Sell/Donate/Discard records, audit events, packing eligibility.
Exit: real workflows and history.

Phase 4 — Boxes/QR:
Box CRUD, BoxItem history, QR generation/scan, lifecycle, one-active-box tests.
Exit: create box, assign item, scan QR and update state.

Phase 5 — Move operations:
Tasks/dependencies, loading/delivery events, unpacking, dashboard.
Exit: manual move flow works without AI.

Phase 6 — Capture foundation:
Camera permissions, CaptureSession/MediaAsset, upload/retry, secure storage, processing job state.
Exit: reliable resumable media upload.

Phase 7 — AI Inventory:
Vision/OCR provider abstraction, detection/classification, proposals/provenance, Final Review, dedup safeguards.
Exit: user confirms AI proposals into inventory.

Phase 8 — Listing/Pricing:
Listing CRUD/variants, generation adapter, comparables, confidence/limitations, external handoff.
Exit: draft works; pricing only evidence-backed.

Phase 9 — Offline/Hardening:
Local persistence/sync queue, conflict handling, security review, retention jobs, performance/accessibility/device QA.
Exit: critical workflows survive poor connectivity and restarts.

Phase 10 — Release:
App metadata/permissions, privacy/legal review, monitoring, backup/restore, beta testing.

Do not start all phases at once. Each phase must meet exit criteria before dependent work proceeds.

# 24. First Codex Task

Ask Codex to:
1. Inspect environment and repository.
2. Read this entire specification.
3. Identify available Xcode/macOS/build tools and backend runtime.
4. Produce concise implementation plan and assumptions.
5. Create only minimal Phase 0 foundation.
6. Implement backend health check, database connection and smoke test.
7. Add AGENTS.md with mandatory rules.
8. Run tests and report actual output.
9. Do not fabricate successful builds/tests.
10. Stop and report blockers if required tooling is unavailable.

After Phase 0 is verified, proceed to Phase 1.

# 25. Design Direction

- Swiss Tech, minimalist, structured and functional.
- Clear typography and spacing.
- Calm neutral base with restrained accent color.
- Avoid decorative gradients and excessive cards.
- Prioritize legibility and actionable hierarchy.
- Home guides the next step.
- Inventory supports efficient scanning, sorting and searching.
- Every primary action has a clear result.

Brand identity/logo details are not locked here. Do not spend implementation time inventing a new brand system unless separately requested.

# 26. Final Handoff

This is a consolidated baseline, not a claim that the product is implemented.

Codex must treat confirmed decisions as requirements, recommendations as provisional defaults and open questions as unresolved. Build in phases, test critical lifecycles, isolate demo functionality from production and report limitations honestly.

Primary success criterion: a user can create a move project, inventory belongings, make and track decisions, pack items into QR-coded boxes, track loading/delivery, unpack and continue using MOVIQUBE as a home inventory.
