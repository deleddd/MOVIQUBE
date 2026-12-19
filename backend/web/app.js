"use strict";
const $ = (s) => document.querySelector(s),
  root = $("#root"),
  dialog = $("dialog"),
  modal = $("#modal");
const logo = $("#logo").innerHTML,
  art = '<img src="/move.svg" alt="">';
const esc = (x) =>
  String(x ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;");
const btn = (action, text, cls = "", id = "") =>
  `<button type="button" class="${cls}" data-action="${action}" data-id="${esc(id)}">${esc(text)}</button>`;
const field = (key, label, value = "", attrs = "required maxlength=120") =>
  `<label>${label}<input name="${key}" value="${esc(value)}" ${attrs}></label>`;
const option = (id, label, selected) =>
  `<option value="${esc(id)}" ${id === selected ? "selected" : ""}>${esc(label)}</option>`;
const choices = {
  KEEP: "Оставить",
  SELL: "Продать",
  DONATE: "Отдать",
  DISCARD: "Утилизировать",
};
const statuses = {
  DRAFT: "Черновик",
  PUBLISHED: "Опубликовано",
  SOLD: "Продано",
  PENDING: "Ожидает решения",
  ARRANGED: "Запланировано",
  DONATED: "Передано",
  DISPOSED: "Утилизировано",
};
const errorBox = '<p class="error" role="alert"></p>';
const icon = (path) =>
  `<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${path}"/></svg>`;
let busy = false,
  user,
  projects = [],
  project,
  homes = [],
  rooms = [],
  items = [],
  submitModal;
const base = () => "/projects/" + project.id;
const roomName = (r) =>
  (homes.find((h) => h.id === r.home_id)?.name || "") + " · " + r.name;
const roomOptions = (id) =>
  rooms.map((r) => option(r.id, roomName(r), id)).join("");
async function api(path, method = "GET", body) {
  const headers = {
    "Content-Type":
      body instanceof Blob ? "application/octet-stream" : "application/json",
  };
  if (sessionStorage.token)
    headers.Authorization = "Bearer " + sessionStorage.token;
  const res = await fetch("/api/v1" + path, {
    method,
    headers,
    body: body instanceof Blob ? body : JSON.stringify(body),
    cache: "no-store",
  });
  if (res.status === 204) return;
  const data = await res.json();
  if (res.ok) return data;
  if (data.detail === "paid_disabled")
    throw Error("Платный запрос не разрешён. Проверьте настройки GPT.");
  if (data.detail === "local_unavailable")
    throw Error(
      "Qwen пока недоступна. Проверьте запуск контейнера assistant. Платный запрос не отправлялся.",
    );
  if (data.detail === "gpt_unavailable")
    throw Error(
      "Нет ответа GPT. Проверьте доступ к модели, сеть и квоту OpenAI.",
    );
  if (res.status === 401 && sessionStorage.token) {
    reset();
    throw Error("Сессия истекла. Войдите снова.");
  }
  if (res.status === 409) {
    if (
      [
        "Dependency cycle",
        "Prerequisite unfinished",
        "Task has dependents",
        "Completed dependent",
      ].includes(data.detail)
    )
      throw Error(
        "Проверьте зависимости задач. Сначала измените связанные задачи.",
      );
    if (path.includes("register")) throw Error("Этот логин уже занят.");
    if (typeof data.detail === "object")
      throw Error("Запись изменилась. Закройте форму и обновите список.");
    throw Error(
      "Действие заблокировано. Проверьте статус вещи и связанные операции.",
    );
  }
  throw Error(
    {
      401: "Проверьте логин и пароль.",
      404: "Запись недоступна. Обновите список.",
      422: "Проверьте значения и длину полей.",
    }[res.status] || "Не удалось выполнить запрос. Повторите позже.",
  );
}
async function all(path) {
  let out = [];
  while (true) {
    const page = await api(path + "?offset=" + out.length);
    out.push(...page);
    if (page.length < 100) return out;
  }
}
async function run(fn) {
  if (busy) return;
  busy = true;
  root.inert = true;
  modal.inert = true;
  $("#wait").hidden = false;
  document.querySelectorAll(".error").forEach((e) => (e.textContent = ""));
  try {
    await fn();
  } catch (err) {
    const message =
      err instanceof TypeError
        ? "Нет связи с сервером. Проверьте список перед повтором."
        : err.message;
    const box = $(dialog.open ? "dialog .error" : "main .error");
    if (box) {
      box.textContent = message;
      box.scrollIntoView({ block: "nearest" });
    } else
      root.innerHTML = `<div class="wrap">${esc(message)} ${btn("refresh", "Повторить")}</div>`;
  } finally {
    busy = false;
    root.inert = false;
    modal.inert = false;
    $("#wait").hidden = true;
  }
}
function reset() {
  resetScans();
  clearConversation();
  boxes = [];
  tab = "overview";
  sessionStorage.removeItem("token");
  dialog.close();
  modal.replaceChildren();
  items = [];
  projects = [];
  rooms = [];
  homes = [];
  project = user = null;
  login(false);
}
function login(register) {
  root.innerHTML = `<div class="split"><section class="hero">${logo}<div><h1>Ваш переезд<br><span>под контролем</span></h1><p>Соберите вещи в один каталог и решите, что взять с собой в новый дом.</p></div>${art}</section>
 <section class="auth"><form class="stack" id="auth"><div><h1>${register ? "Создать аккаунт" : "Вход в MOVIQUBE"}</h1><p class="muted">${register ? "Начните планировать свой переезд." : "Введите данные своего аккаунта."}</p></div>
 <label>Логин<div class="control">${icon("M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2")}<input name="username" autocomplete="username" placeholder="Ваш логин" required pattern="[a-zA-Z0-9_.\\-]{3,64}"></div>${register ? "<small>3–64 символа, латиница, цифры, точка, дефис или _</small>" : ""}</label>
 <label>Пароль<div class="control">${icon("M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3")}<input type="password" name="password" autocomplete="${register ? "new" : "current"}-password" placeholder="${register ? "От 12 символов" : "Введите пароль"}" minlength="12" maxlength="128" required><button type="button" class="link" data-action="eye" aria-label="Показать пароль">${icon("M2 12Q12 -3 22 12Q12 27 2 12M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0")}</button></div></label>
 ${errorBox}<button class="primary">${register ? "Зарегистрироваться" : "Войти"}　→</button><footer class="muted">${register ? "Уже есть аккаунт?" : "Нет аккаунта?"} ${btn(register ? "login" : "register", register ? "Войти" : "Зарегистрироваться", "link")}</footer></form></section></div>`;
  $("#auth").onsubmit = (e) => {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.target));
    run(async () => {
      sessionStorage.token = (
        await api(register ? "/auth/register" : "/auth/login", "POST", data)
      ).access_token;
      root.replaceChildren();
      await load();
    });
  };
}
async function load(id = project?.id) {
  if (!sessionStorage.token) return login(false);
  user = await api("/users/me");
  projects = await all("/projects");
  const next = projects.find((p) => p.id === id) || projects[0];
  if (next) {
    const path = "/projects/" + next.id;
    [homes, rooms, items, boxes, plan] = await Promise.all([
      ...["/homes", "/rooms", "/items", "/boxes"].map((x) => all(path + x)),
      api(path + "/dashboard"),
    ]);
  }
  if (project?.id !== next?.id) {
    resetScans();
    clearConversation();
    tab = "overview";
    month = null;
    selectedDay = null;
  }
  project = next;
  dashboard();
  if (location.hash.startsWith("#box=")) await followLabel();
}
function dashboard() {
  root.innerHTML = `<header class="row between">${logo}<div class="row"><span class="muted">${esc(user.username)}</span>${btn("logout", "Выйти", "link")}</div></header>
 <section class="wrap stack"><div class="banner"><div class="stack grow"><h1>${project ? "Мой переезд" : "Первый переезд"}</h1>
 ${project ? `<select aria-label="Проект" id="project">${projects.map((p) => option(p.id, p.name, project.id)).join("")}</select>${btn("moveDate", project.move_date ? "Переезд · " + pretty(project.move_date) : "Указать дату переезда", "link")}` : "<p>Создайте проект, чтобы добавить комнаты и вещи.</p>"}
 <div class="row">${btn("project", "+ Новый проект", project ? "" : "primary")}${project ? btn("places", "Дома и комнаты") : ""}</div></div>${art}</div>
 ${errorBox}
 ${
   project
     ? `<nav class="row" id="tabs"></nav><section id="overview"></section><section id="inventory" class="stack"><div class="row between"><h2>Вещи</h2><div class="row">${btn("refresh", "Обновить", "link")}${btn("edit", "+ Добавить вещь", "primary")}</div></div>
 <div class="filters"><input type="search" aria-label="Поиск" id="search" placeholder="Поиск по вещам и категориям"><select id="room" aria-label="Комната"><option value="">Все комнаты</option>${roomOptions()}</select><select id="decision" aria-label="Решение"><option value="">Все решения</option><option value="none">Без решения</option>${Object.entries(
   choices,
 )
   .map(([v, t]) => option(v, t))
   .join("")}</select></div>
 <div class="list"></div></section><section id="assistant" hidden></section><section id="scans" hidden></section><section id="packing" hidden></section>`
     : ""
 }</section>`;
  if (project) {
    $("#project").onchange = (e) => {
      const id = e.target.value;
      e.target.value = project.id;
      run(() => load(id));
    };
    $(".filters").oninput = list;
    renderPacking();
    list();
  }
}
function list() {
  const q = $("#search").value.trim().toLowerCase(),
    room = $("#room").value,
    d = $("#decision").value;
  const names = new Map(rooms.map((r) => [r.id, roomName(r)]));
  const rows = items.filter(
    (i) =>
      (!room || room === i.room_id) &&
      (!d || d === (i.decision || "none")) &&
      [
        i.name,
        i.brand,
        i.model,
        i.category,
        names.get(i.room_id),
        boxFor(i.id)?.code,
      ]
        .join(" ")
        .toLowerCase()
        .includes(q),
  );
  $("#inventory .list").innerHTML =
    rows
      .map(
        (i) =>
          `<article class="entry"><div class="grow"><b>${esc(i.name)} × ${i.quantity}</b><p class="muted">${esc([names.get(i.room_id) || "Без комнаты", i.category, boxFor(i.id)?.code].filter(Boolean).join(" · "))}</p></div>${btn("decision", choices[i.decision] || "Принять решение", "tag", i.id)}${boxFor(i.id) ? btn("box", boxFor(i.id).code, "", boxFor(i.id).id) : btn("edit", "Изменить", "", i.id)}</article>`,
      )
      .join("") ||
    `<p class="empty muted">${items.length ? "Ничего не найдено. Измените фильтры." : "Здесь появятся ваши вещи. Добавьте первую вещь."}</p>`;
}
function openForm(title, html, save, handler) {
  modal.className = "stack";
  modal.innerHTML = `<div class="row between"><h2 class="grow">${esc(title)}</h2>${btn("close", "Закрыть", "link")}</div>${html}${errorBox}${save ? `<button class="primary">${save}</button>` : ""}`;
  submitModal = handler;
  if (!dialog.open) dialog.showModal();
}
modal.onsubmit = (e) => {
  e.preventDefault();
  if (!submitModal) return;
  const data = Object.fromEntries(new FormData(modal));
  run(async () => {
    const id = await submitModal(data);
    dialog.close();
    await load(id);
  });
};
function editor(i) {
  openForm(
    i ? "Карточка вещи" : "Новая вещь",
    `
 ${field("name", "Название", i?.name)}
 <div class="cols">${field("quantity", "Количество", i?.quantity || 1, 'type="number" min="1" max="999999" required')}<label>Комната<select name="room_id"><option value="">Без комнаты</option>${roomOptions(i?.room_id)}</select></label></div>
 <div class="cols">${[
   ["category", "Категория"],
   ["brand", "Марка"],
   ["model", "Модель"],
   ["condition", "Состояние"],
 ]
   .map(([key, title]) => field(key, title, i?.[key], "maxlength=120"))
   .join("")}</div>
 <label>Заметки<textarea name="notes" maxlength="4000">${esc(i?.notes)}</textarea></label>
 ${i ? btn("delete", "Удалить вещь", "danger", i.id) : ""}`,
    "Сохранить",
    async (data) => {
      for (const k in data) data[k] = data[k].trim() || null;
      data.quantity = Number(data.quantity);
      if (i)
        await api("/items/" + i.id, "PATCH", { ...data, version: i.version });
      else await api(base() + "/items", "POST", data);
    },
  );
}
async function decisions(i) {
  const path = "/items/" + i.id;
  const { active: a, events } = await api(path + "/actions");
  const locked = a && !["DRAFT", "PENDING"].includes(a.status);
  const advance = {
    DRAFT: ["PUBLISHED", "Подтвердить публикацию"],
    PUBLISHED: ["SOLD", "Подтвердить продажу"],
    PENDING: ["ARRANGED", "Запланировать"],
    ARRANGED:
      i.decision === "DONATE"
        ? ["DONATED", "Подтвердить передачу"]
        : ["DISPOSED", "Подтвердить утилизацию"],
  }[a?.status];
  const summary = `<p>Решение <b>${choices[i.decision] || "не принято"}</b></p>${a ? `<p>${statuses[a.status]} · ${esc(a.details)} ${esc(a.scheduled_on)}</p>` : ""}`;
  const log = `<details><summary>История (${events.length})</summary>${events.map((e) => `<p>${esc(new Date(e.recorded_at).toLocaleString("ru"))} · ${choices[e.new_decision]} · ${esc(statuses[e.reason] || e.reason)}</p>`).join("")}</details>`;
  openForm(
    i.name,
    summary +
      (a?.status === "DRAFT"
        ? btn("listing", "Черновик объявления")
        : a?.listing_text
          ? `<details><summary>Текст объявления</summary><p class="listingText">${esc(a.listing_text)}</p></details>`
          : "") +
      (advance ? btn("advance", advance[1]) : "") +
      log +
      (locked
        ? ""
        : `
 <label>Что сделать с вещью?<select name="decision" required><option value="">Выберите решение</option>${Object.entries(
   choices,
 )
   .filter(([v]) => v !== i.decision)
   .map(([v, t]) => option(v, t))
   .join("")}</select></label>
 ${i.decision ? field("reason", "Причина изменения") : ""}
 ${a ? "<p>Текущая запись будет перенесена в архив.</p>" : ""}`),
    locked ? null : "Подтвердить решение",
    async (data) => {
      await api(path + "/decision", "POST", {
        reason: "Первое решение",
        ...data,
        version: i.version,
        confirmed: true,
      });
    },
  );
  if (a?.status === "DRAFT")
    $('[data-action="listing"]').onclick = () => listingEditor(i, a);
  if (advance)
    $('[data-action="advance"]').onclick = () => {
      const [status, title] = advance;
      let form = "";
      if (status === "ARRANGED")
        form =
          field(
            "details",
            i.decision === "DONATE"
              ? "Получатель"
              : "Способ и пункт утилизации",
          ) + field("scheduled_on", "Дата", "", "type=date required");
      if (status === "PUBLISHED")
        form =
          "<p>Подтвердите, что вы уже опубликовали объявление самостоятельно.</p>" +
          field(
            "details",
            "Площадка или ссылка",
            "",
            "maxlength=2000 required",
          );
      openForm(i.name, summary + form, title, async (data) => {
        await api(path + "/actions", "POST", {
          ...data,
          status,
          confirmed: true,
          version: i.version,
        });
      });
    };
}
document.addEventListener("click", (e) => {
  const button = e.target.closest("[data-action]");
  if (!button || busy) return;
  const { action, id } = button.dataset;
  const i = items.find((x) => x.id === id);
  switch (action) {
    case "login":
    case "register":
      login(action === "register");
      break;
    case "eye": {
      const el = $("[name=password]");
      el.type = el.type === "text" ? "password" : "text";
      button.setAttribute(
        "aria-label",
        el.type === "text" ? "Скрыть пароль" : "Показать пароль",
      );
      break;
    }
    case "logout":
      run(async () => {
        try {
          await api("/auth/logout", "POST");
        } finally {
          reset();
        }
      });
      break;
    case "refresh":
      run(() => load());
      break;
    case "close":
      dialog.close();
      break;
    case "project":
      openForm(
        "Новый проект",
        field("name", "Название") +
          field("move_date", "Дата переезда, если известна", "", "type=date"),
        "Создать",
        async (data) =>
          (
            await api("/projects", "POST", {
              ...data,
              move_date: data.move_date || null,
              timezone:
                Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
            })
          ).id,
      );
      break;
    case "places":
      openForm(
        "Дома и комнаты",
        homes
          .map(
            (h) =>
              `<div><b>${esc(h.name)}</b><p class="muted">${esc(
                rooms
                  .filter((r) => r.home_id === h.id)
                  .map((r) => r.name)
                  .join(", ") || "Пока без комнат",
              )}</p></div>`,
          )
          .join("") +
          `<label>Добавить<select name="home"><option value="">Новый дом</option>${homes.map((h) => option(h.id, "Комнату в " + h.name)).join("")}</select></label>` +
          field("name", "Название"),
        "Добавить",
        async (data) => {
          await api(
            data.home ? "/homes/" + data.home + "/rooms" : base() + "/homes",
            "POST",
            { name: data.name },
          );
        },
      );
      break;
    case "edit":
      editor(i);
      break;
    case "delete":
      openForm(
        "Удалить вещь?",
        `<p>${esc(i.name)}</p>`,
        "Удалить",
        async () => {
          await api("/items/" + id + "?version=" + i.version, "DELETE");
        },
      );
      break;
    case "decision":
      run(() => decisions(i));
      break;
  }
});
