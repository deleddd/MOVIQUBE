# MOVIQUBE

## Запуск на компьютере

1. Установите и запустите [Docker Desktop](https://www.docker.com/products/docker-desktop/) или Docker Engine с Compose v2.
2. Скачайте проект через **Code → Download ZIP** и распакуйте архив.
3. В Windows запустите **start.bat**. На macOS и Linux откройте терминал в папке проекта и выполните `sh start.sh`.
4. Откройте **http://localhost:8000/** и зарегистрируйтесь. Создайте проект, дом и комнату.

При первом запуске Docker скачает образы, модель распознавания YOLOX Tiny и языковую модель Qwen3 1.7B (около 1,1 ГБ). Дождитесь окончания загрузки. Проверить её ход можно в другом терминале командой `docker compose logs -f model-setup`. Веса Qwen сохраняются в отдельном томе Docker.

## Веб-ассистент

В проекте откройте **Ассистент**. Попробуйте «Где лампа?», «Мои задачи» или «Как упаковать посуду?». Место вещи, задачи и прогресс берутся из проекта. Для двух готовых вопросов об упаковке посуды и первом дне есть встроенные памятки. На другие общие вопросы отвечает локальная Qwen, которая учитывает предыдущий вопрос. В редакторе объявления можно сгенерировать текст, проверить его и вставить в форму перед сохранением.

Распознавание и Qwen работают на вашем компьютере без API-ключа и платы за запросы. Скорость ответа зависит от процессора. Для запуска без языковой модели выполните `docker compose up -d --build --wait db api` в папке проекта. Поиск по каталогу и просмотр прогресса останутся доступны.

### Платный GPT по желанию

По умолчанию выключен. Для подключения нужен доступ к модели `gpt-6.3-astra` в OpenAI API.

1. В разделе **Ассистент → Настройка GPT** скопируйте идентификатор пользователя.
2. Создайте локальный файл `.env` рядом с `docker-compose.yml`. Задайте в нём `MOVIQUBE_AI_USER_ID` равным этому идентификатору и `OPENAI_API_KEY` равным ключу API. Храните ключ на сервере и не публикуйте файл.
3. Повторно запустите приложение. Выберите GPT и проверьте текст в окне подтверждения. Каждый платный запрос требует подтверждения. Из проекта передаются только показанные характеристики вещи или текущий вопрос. Автоматического переключения с Qwen на GPT нет.

## Хранение данных

База данных и файлы хранятся в локальном томе Docker. Остановка через `docker compose down` сохраняет данные.
Не добавляйте `-v`, если хотите сохранить данные. Для повторного запуска используйте тот же каталог.
GitHub хранит код проекта. Ваши аккаунты, фотографии и проекты туда не отправляются.

## Development

iOS-first moving assistant. See [requirements](docs/MOVIQUBE_MASTER_SPECIFICATION.md) and [implementation plan](docs/PLAN.md).

For local development use Python 3.12, uv 0.13.9, Make and Docker Compose v2.
Run `make setup check` then `make run` from the checkout. Alternatively use
`docker compose up -d --build --wait` for the full stack. A host API expects a llama.cpp server at `MOVIQUBE_LOCAL_AI` (default `http://127.0.0.1:18080`). Use one API at a time.
Check `curl -fsS http://127.0.0.1:8000/health` for database connectivity and
open /docs for interactive API documentation. Stop containers with
`docker compose down`. The named volume retains data.

Local-only credentials in .env.example match defaults. For a fresh custom
database set POSTGRES_PASSWORD in .env and export matching PGPASSWORD for
host commands. Do not expose this development configuration publicly.

For a corporate CA, set CA_BUNDLE to your trusted PEM path and use
`docker compose -f docker-compose.yml -f compose.ca.yml up -d --build --wait`.

## Phase 1 API

Use /api/v1. POST /auth/register or /auth/login with username (3–64 ASCII
letters, digits, dot, underscore or hyphen) and password (12–128 characters).
Supply access_token as a Bearer token. Sessions expire after 12 hours.
POST /auth/refresh rotates a valid session. POST /auth/logout revokes it.
GET /users/me returns the current account. This local auth prototype needs
rate limiting, account recovery and a provider decision before production.

POST /projects with name, optional move_date and optional IANA timezone
(default UTC). GET /projects or /projects/{id}. PATCH with the current
version and name or move_date (null clears date). DELETE with ?version=N
archives the project and hides descendants. A stale version returns 409
with current data. Other owners receive 404. POST a name to
/projects/{id}/homes then /homes/{id}/rooms. GET /projects/{id}/homes
or /projects/{id}/rooms to reload. Lists take offset and return up to 100.
Each request uses one transaction. POST creates are not idempotent.
Check the lists before retrying interrupted writes.

Startup applies ordered SQL files in backend/migrations under a transaction
lock. Add new files instead of editing applied migrations. Tests create and
drop isolated schemas on the local development database. Use only a local
disposable PostgreSQL instance for checks.

## Phase 2 — manual inventory

Under /api/v1, POST /projects/{id}/items accepts name (1–120 characters),
quantity (1–999999, default 1), optional room_id, category, brand, model,
condition and notes (up to 4000 characters). GET the collection with offset,
q (literal case-insensitive substring in name/category/brand/model/room),
room_id and category (exact case-insensitive match). Pages contain at most
100 rows. GET /items/{id} returns the current item. PATCH that path with
version and changes. Null clears optional fields. DELETE with ?version=N
archives the item. 409 includes the current item in detail. Refresh before
reapplying edits. Missing or inaccessible resources return 404. Migration
002 stores a snapshot with actor and version in the same transaction for
each write, including soft deletion. History remains in PostgreSQL.

### iOS 17+ simulator

Run the backend on the simulator host (localhost port 8000). On a Mac
with Xcode and XcodeGen, run the following from the repository root.

```sh
cd apps/ios
xcodegen generate
open MOVIQUBE.xcodeproj
```

Select MOVIQUBE and an iOS simulator in Xcode. Use local test credentials
only. The debug client uses HTTP on localhost, keeps its token in memory
and requires sign-in after relaunch. No offline writes or automatic retries.
After an ambiguous network failure refresh before creating a record again.
The catalog fetches all pages and searches locally. A physical phone needs
a separate reachable HTTPS endpoint and signing setup.

Manual acceptance check: register, create a project, expand «Дома и комнаты»,
add a home and a room. Add an item, search by brand, filter by room, edit
quantity, then relaunch and sign in. Verify the updated quantity and room,
delete with confirmation and pull to refresh. Test a stale edit from two
clients. The second save should prompt a refresh.

## Web and decisions

Run `make setup check` and `make run`, or use `docker compose up -d --build`.
Visit http://127.0.0.1:8000/ in a local browser. FastAPI serves backend/web
and the existing API on the same origin. No frontend build is required.
The Russian UI uses sessionStorage for a per-tab bearer token. Use local
development credentials only. The client loads all pages for local filtering.
Create a project, optionally add a home then its rooms, and add an item.
Select «Принять решение» to sort it. Click its decision again for history
and the next action. Use refresh after conflicts or uncertain writes.

Migration 003 adds decisions, linked actions and audit events. Authenticated
POST /api/v1/items/{id}/decision takes version, confirmed (true), decision
(KEEP, SELL, DONATE or DISCARD) and reason. Only unpacked KEEP items are
eligible for packing. Changing an initial draft or pending action archives
it. GET /api/v1/items/{id}/actions returns the active record and events.
POST to that path with version, confirmed and status to advance one step.

- SELL starts at DRAFT. PUBLISHED requires details identifying an external
  listing. SOLD requires separate confirmation. No marketplace API is called.
- DONATE and DISCARD start at PENDING. ARRANGED requires details (recipient
  or disposal route) and scheduled_on (YYYY-MM-DD). Confirm DONATED or
  DISPOSED after the actual event.

Published, arranged and completed actions block decision changes, edits and
deletion pending a future resolution workflow. To delete a draft or pending
item, first change its decision to KEEP. Decisions currently have a web UI
only. Offline sync and physical box assignment are outside this slice.

Optional browser smoke test on Linux after setup (requires Chromium):
```sh
PYTHONPATH=. uv run --with playwright python scripts/web_smoke.py
```
Override CHROMIUM for another executable. The test runs an isolated API on
port 18011 and creates and drops a temporary schema on the development DB.

## Boxes and moving day

In the web catalog choose «Оставить», then «Коробки» → «Новая коробка».
Open the box to add a whole inventory entry, remove it or transfer it to
another open box. The search accepts a code, room or item name. Confirm
packing only when finished. Packed boxes are locked. Confirm loading and
delivery separately. After delivery, unpack entries into individual rooms
or confirm the entire remainder at its destination. An unspecified final
room clears the old location. Partial boxes stay DELIVERED until empty.

Choose «QR-этикетка» then print or select Save as PDF in the browser.
Scan with the phone's normal camera and sign in as the project owner.
The QR stores a stable URL with an opaque UUID. No content or credentials
are encoded. Set MOVIQUBE_PUBLIC_URL to your trusted, stable HTTPS origin
before printing labels for other devices. Restart the API after changing it.
The default uses the request origin. A localhost URL only works locally.
The app requires connectivity. Physical print and phone scanning need
device validation. Reprint the label if the fragile flag or origin changes.

Migration 004 stores assignment history and box events. Under /api/v1:
- GET/POST /projects/{id}/boxes lists or creates boxes. GET/PATCH/DELETE
  /boxes/{id} reads, edits or archives an empty box. GET /boxes/{id}/qr
  returns a PNG data URI and link. All routes require the owner's token.
- POST /boxes/{id}/items takes version, item_id, item_version and optionally
  from_box_id plus from_version for an atomic transfer. DELETE
  /boxes/{id}/items/{item_id}?version=N unassigns before packing.
- POST /boxes/{id}/events takes version, confirmed=true and the next status
  PACKED, LOADED, DELIVERED or UNPACKED. POST /boxes/{id}/items/{item_id}/unpack
  accepts version, confirmed=true and room_id (nullable). Stale writes
  return 409. Refresh before retrying.

## Web overview and move plan

Open «Обзор» to see counts of sorted inventory entries, unpacked boxes and
completed tasks. The calendar uses project-local dates. Select a day to
filter tasks, or choose «Все даты». Edit the move date from the project
banner. «Осмотр комнат» creates one editable inspection task per selected
room, defaulting to the current move date. Rescheduling a move leaves
existing task dates intact. Repeating the selection skips existing entries.

The server suggests the first actionable step. Due and overdue unblocked
tasks come first, followed by sorting, pending handoffs, packing, box
transitions and remaining tasks. Before the scheduled move day it defers
loading suggestions. Recommendations never confirm a physical action.
Refresh to account for a new day or changes in another client. No push
reminders or automatic completion are enabled.

Migration 005 adds project-scoped tasks, one optional prerequisite per task
and a versioned audit trail. Under /api/v1 with owner authorization:

- GET /projects/{id}/dashboard returns today, tasks, progress and next_action.
  GET /projects/{id}/move-plan and /next-action under the same project
  return the schedule and recommendation separately.
- POST /projects/{id}/tasks accepts title, optional due_date and depends_on.
  POST /projects/{id}/inspections accepts room_ids (1–200 entries).
- PATCH /tasks/{id} requires version and at least one of title, due_date,
  depends_on or done. Null clears a deadline or prerequisite. DELETE
  /tasks/{id}?version=N archives the task. Cycles, stale writes, completion
  before a prerequisite and deleting a dependency return 409.

Run make check and the Chromium smoke test above to verify this flow.

## Room capture and review (web)

Run `make setup check` then `make run`, or rebuild with
`docker compose up -d --build api` when the database is running. Setup
downloads the official [YOLOX Tiny ONNX release](https://github.com/Megvii-BaseDetection/YOLOX/releases/tag/0.1.1rc0)
and verifies the pinned SHA-256 before use. See docs/YOLOX-LICENSE.
The model is ignored by Git. CPU inference runs locally in a separate
process. No media goes to an external recognition service.

1. Choose «Съёмка», a room and «Новый сеанс». Select existing files or
   use the device file picker with a rear camera hint on supported devices.
   Use HTTPS or localhost. Allow camera access only when capturing.
2. Upload JPEG, PNG or WebP (up to 25 MP) or short MP4, MOV or WebM videos
   (up to 4096 × 2160 pixels). Each file must be at most 64 MiB. Codec
   support depends on PyAV. HEIC isn't supported. Use «Пауза» between
   uploads or «Приостановить» during transfer. An in-flight job can finish.
   Resume by selecting the same session and file after reconnecting.
3. Review any darkness/detail warnings and check the crops. Up to 12 frames
   are sampled about two seconds apart in the first 24 seconds, within
   1501 decoded frames. Split longer captures. The limited set of household
   classes and quality heuristics cannot certify room coverage. Scores are
   uncalibrated. Inspect repeated objects and incorrect labels manually.
4. Edit name, quantity or room, split a proposal, reject it or link it to an
   existing item. Only confirmation creates new inventory rows. Review is
   final for a proposal. Correct inventory entries through the catalog.

Migration 006 stores original chunks, jobs, crops, decisions and observations
in the development database. Source files and backups may contain sensitive
data. Use test media only. There is no automated deletion or retention
schedule yet. Before deployment define separate photo and video policies,
recovery windows, storage quotas, encryption and production worker isolation.

Authenticated routes under /api/v1:
- POST /rooms/{room}/sessions, GET /projects/{project}/sessions,
  GET /sessions/{id} and PATCH /sessions/{id}?paused=true|false.
- POST /sessions/{id}/media with kind (photo or video), size and SHA-256
  hex in sha256. Use the returned received offset for PUT
  /sessions/{id}/media/{media}?offset=N with raw 1 MiB chunks (short final
  chunk allowed). The same hash in a session resumes the same upload.
- The final chunk queues a job automatically. The application polls PostgreSQL
  and claims jobs with SKIP LOCKED. Stale claims expire after two minutes.
  Inference times out after 80 seconds. POST /sessions/{id}/media/{media}/retry
  requeues failed processing. Run with MOVIQUBE_WORKER=0 to disable the local
  consumer. Health checks only test the database.
- GET /sessions/{id}/proposals and POST /sessions/{id}/review/{proposal}
  with action confirm (entries with name, quantity and optional room_id),
  link (item_id) or reject. A second review returns 409.

The optional browser test uses scikit-image v0.24.0 skimage/data/coffee.png
and a three-second video of that image. Set SCAN_PHOTO and SCAN_VIDEO to
these local paths when running scripts/web_smoke.py. Generate the video with
`ffmpeg -loop 1 -i coffee.png -t 3 -r 4 -pix_fmt yuv420p coffee.mp4`.
