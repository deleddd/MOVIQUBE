"use strict";
let plan, month, selectedDay;
const pretty = (iso) =>
  new Date(iso + "T12:00:00Z").toLocaleDateString("ru", {
    day: "numeric",
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
const taskById = (id) => plan.tasks.find((t) => t.id === id);
function suggestion() {
  const { type, target_id: id } = plan.next_action;
  const name = items.find((i) => i.id === id)?.name;
  const code = boxes.find((b) => b.id === id)?.code;
  const task = taskById(id);
  const [title, why, caption] = {
    review_scan: [
      "Проверьте найденные вещи",
      "После съёмки остались предложения. В каталог попадут только подтверждённые вещи.",
      "Перейти к проверке",
    ],
    add: [
      "Добавьте первую вещь",
      "Начните с любой комнаты. Решение по каждой вещи можно принять позже.",
      "Добавить вещь",
    ],
    sort: [
      name,
      "Выберите, что взять с собой, продать, отдать или утилизировать.",
      "Принять решение",
    ],
    prepare: [
      name,
      "Проверьте следующий шаг в карточке вещи.",
      "Открыть карточку",
    ],
    newbox: [
      "Создайте коробку",
      "Есть вещи с решением «Оставить», которые ещё не упакованы.",
      "Создать коробку",
    ],
    fill: [
      "Добавьте вещи в " + code,
      "Часть вещей ещё не распределена по коробкам.",
      "Открыть коробку",
    ],
    IN_PROGRESS: [
      "Проверьте " + code,
      "Когда все вещи внутри, подтвердите упаковку.",
      "Проверить состав",
    ],
    PACKED: [
      "Подготовьте " + code + " к погрузке",
      "Подтвердите погрузку, когда коробка окажется в машине.",
      "Открыть коробку",
    ],
    LOADED: [
      "Проверьте доставку " + code,
      "Коробка погружена. Отметьте доставку только после получения.",
      "Открыть коробку",
    ],
    DELIVERED: [
      "Распакуйте " + code,
      "Распределите доставленные вещи по комнатам.",
      "Открыть коробку",
    ],
    task: [
      task?.title,
      task?.overdue
        ? "Срок прошёл · " + pretty(task.due_date)
        : task?.due_date
          ? "Срок · " + pretty(task.due_date)
          : "Задача готова к выполнению.",
      "К задаче",
    ],
    wait_move: [
      "Коробки готовы к переезду",
      "В день переезда проверьте погрузку каждой коробки.",
      "К коробкам",
    ],
    waiting: [
      "Проверьте запланированные действия",
      "Остались открытые объявления или запланированные передачи и утилизация.",
      "К вещам",
    ],
    review: [
      "Проверьте итоговый список",
      "У всех вещей есть решение. Убедитесь, что ничего не забыли.",
      "К вещам",
    ],
  }[type];
  return `<div class="next stack"><b>Следующий шаг</b><h2>${esc(title)}</h2><p>${esc(why)}</p>${btn("nextStep", caption + " →", "primary")}</div>`;
}
function renderPlan() {
  const p = plan.progress;
  const progress = [
    ["Решения", p.sorted, p.items],
    ["Распаковано коробок", p.unpacked, p.boxes],
    ["Задачи", p.done, p.tasks],
  ];
  $("#overview").innerHTML =
    `<div class="stack"><div class="summary">${suggestion()}<div class="meters stack">${progress.map(([label, value, total]) => `<label>${label}<b>${value} / ${total}</b><progress value="${value}" max="${total || 1}"></progress></label>`).join("")}</div></div>
 <div class="row between"><h2>План переезда</h2><div class="row">${btn("refresh", "Обновить", "link")}${rooms.length ? btn("inspectRooms", "Осмотр комнат") : ""}${btn("newTask", "+ Задача", "primary")}</div></div>
 <div class="agenda"><aside id="calendar"></aside><div id="taskList"></div></div></div>`;
  renderCalendar();
}
function renderCalendar() {
  month ??= plan.today.slice(0, 7);
  const start = new Date(month + "-01T00:00:00Z");
  const label = start.toLocaleDateString("ru", {
    month: "long",
    year: "numeric",
    timeZone: "UTC",
  });
  const count = new Date(
    Date.UTC(start.getUTCFullYear(), start.getUTCMonth() + 1, 0),
  ).getUTCDate();
  const cells = Array.from({ length: count }, (_, n) => {
    const iso = month + "-" + String(n + 1).padStart(2, "0");
    const classes = [
      iso === plan.today ? "today" : "",
      iso === selectedDay ? "chosen" : "",
      iso === project.move_date ? "move" : "",
      plan.tasks.some((t) => t.due_date === iso && !t.completed_at)
        ? "due"
        : "",
    ].join(" ");
    return btn("day", n + 1, classes, iso);
  });
  $("#calendar").innerHTML =
    `<div class="row between"><button data-action="previous" aria-label="Предыдущий месяц">‹</button><b>${label}</b><button data-action="following" aria-label="Следующий месяц">›</button></div>
 <div class="days">${["Пн", "Вт", "Ср", "Чт", "Пт", "Сб", "Вс"].map((x) => "<small>" + x + "</small>").join("")}${"<span></span>".repeat((start.getUTCDay() + 6) % 7)}${cells.join("")}</div>
 <small>● Открытые задачи · ◆ День переезда</small>`;
  const tasks = plan.tasks
    .filter((t) => !selectedDay || t.due_date === selectedDay)
    .sort((a, b) => Number(!!a.completed_at) - Number(!!b.completed_at));
  $("#taskList").innerHTML =
    `${selectedDay ? `<div class="row between"><b>${pretty(selectedDay)}</b>${btn("allDays", "Все даты", "link")}</div>` : ""}
 <div class="list">${
   tasks
     .map((t) => {
       const prerequisite = taskById(t.depends_on);
       const state = t.completed_at
         ? "Выполнено"
         : t.overdue
           ? "Просрочено"
           : t.due_date === plan.today
             ? "Сегодня"
             : "";
       return `<article class="entry"><div class="grow"><b class="${t.completed_at ? "finished" : ""}">${esc(t.title)}</b><p class="${t.overdue ? "danger" : "muted"}">${state ? state + " · " : ""}${t.due_date ? pretty(t.due_date) : "Без срока"}</p>${t.blocked ? `<p>Сначала: ${esc(prerequisite.title)}</p>` : ""}</div><div class="row">${btn("editTask", "Изменить", "link", t.id)}${t.blocked ? "" : btn("toggleTask", t.completed_at ? "Вернуть" : "Готово", "", t.id)}</div></article>`;
     })
     .join("") ||
   '<p class="empty muted">Задач пока нет. Добавьте задачу или выберите другую дату.</p>'
 }</div>`;
}
function taskForm(t) {
  const due = t ? t.due_date : selectedDay || project.move_date;
  openForm(
    t ? "Изменить задачу" : "Новая задача",
    field("title", "Название", t?.title) +
      field("due_date", "Срок", due || "", "type=date") +
      `<label>Сначала выполнить<select name="depends_on"><option value="">Нет условий</option>${plan.tasks
        .filter((x) => x.id !== t?.id)
        .map((x) => option(x.id, x.title, t?.depends_on))
        .join(
          "",
        )}</select></label>${t ? btn("deleteTask", "Удалить задачу", "danger", t.id) : ""}`,
    "Сохранить",
    async (data) => {
      const payload = {
        title: data.title,
        due_date: data.due_date || null,
        depends_on: data.depends_on || null,
      };
      if (t)
        await api("/tasks/" + t.id, "PATCH", {
          ...payload,
          version: t.version,
        });
      else await api(base() + "/tasks", "POST", payload);
      if (payload.due_date) month = payload.due_date.slice(0, 7);
      selectedDay = null;
    },
  );
}
function goNext() {
  const { type, target_id: id } = plan.next_action;
  if (type === "review_scan") {
    scanID = id;
    tab = "scans";
    renderPacking();
    return;
  }
  if (type === "task") return taskForm(taskById(id));
  if (type === "add") return editor();
  if (type === "newbox") return boxForm();
  if (["sort", "prepare"].includes(type))
    return decisions(items.find((i) => i.id === id));
  if (id) return showBox(id);
  tab = type === "wait_move" ? "packing" : "inventory";
  renderPacking();
}
document.addEventListener("click", (e) => {
  const button = e.target.closest("[data-action]");
  if (!button || busy || !project) return;
  const { action, id } = button.dataset;
  const task = taskById(id);
  switch (action) {
    case "moveDate":
      openForm(
        "Дата переезда",
        field("move_date", "Дата", project.move_date || "", "type=date"),
        "Сохранить",
        async (data) => {
          await api(base(), "PATCH", {
            move_date: data.move_date || null,
            version: project.version,
          });
          month = (data.move_date || plan.today).slice(0, 7);
          selectedDay = null;
        },
      );
      break;
    case "nextStep":
      run(goNext);
      break;
    case "inspectRooms": {
      const remaining = rooms.filter(
        (r) => !plan.tasks.some((t) => t.inspection_room_id === r.id),
      );
      if (!remaining.length) {
        openForm(
          "Осмотр комнат",
          "Все комнаты уже добавлены в план.",
          null,
          null,
        );
        break;
      }
      openForm(
        "Осмотр комнат",
        `<p>Выберите комнаты для финальной проверки перед выездом. Сроком станет текущая дата переезда, если она указана.</p>${remaining.map((r) => `<label class="row"><input type="checkbox" name="${r.id}">${esc(roomName(r))}</label>`).join("")}`,
        "Добавить в план",
        async (data) => {
          const room_ids = Object.keys(data);
          if (!room_ids.length) throw Error("Выберите хотя бы одну комнату.");
          await api(base() + "/inspections", "POST", { room_ids });
          selectedDay = null;
          month = (project.move_date || plan.today).slice(0, 7);
        },
      );
      break;
    }
    case "newTask":
      taskForm();
      break;
    case "editTask":
      taskForm(task);
      break;
    case "deleteTask":
      openForm(
        "Удалить задачу?",
        `<p>${esc(task.title)}</p>`,
        "Удалить",
        async () => {
          await api("/tasks/" + id + "?version=" + task.version, "DELETE");
        },
      );
      break;
    case "toggleTask":
      run(async () => {
        await api("/tasks/" + id, "PATCH", {
          version: task.version,
          done: !task.completed_at,
        });
        await load();
      });
      break;
    case "previous":
    case "following": {
      const cursor = new Date(month + "-01T00:00:00Z");
      cursor.setUTCMonth(
        cursor.getUTCMonth() + (action === "previous" ? -1 : 1),
      );
      if (cursor.getUTCFullYear() > 0 && cursor.getUTCFullYear() < 10000)
        month = cursor.toISOString().slice(0, 7);
      selectedDay = null;
      renderCalendar();
      break;
    }
    case "day":
      selectedDay = id === selectedDay ? null : id;
      renderCalendar();
      break;
    case "allDays":
      selectedDay = null;
      renderCalendar();
      break;
  }
});
run(() => load());
