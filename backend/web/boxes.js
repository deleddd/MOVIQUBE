"use strict";
let boxes = [],
  tab = "overview",
  currentBox;
const boxFor = (id) => boxes.find((b) => b.item_ids.includes(id));
const stages = {
  EMPTY: "Пустая",
  IN_PROGRESS: "Сборка",
  PACKED: "Упакована",
  LOADED: "Погружена",
  DELIVERED: "Доставлена",
  UNPACKED: "Распакована",
};
const steps = {
  IN_PROGRESS: ["PACKED", "Упаковка завершена"],
  PACKED: ["LOADED", "Коробка погружена"],
  LOADED: ["DELIVERED", "Коробка доставлена"],
  DELIVERED: ["UNPACKED", "Всё распаковано"],
};
const editable = (b) => ["EMPTY", "IN_PROGRESS"].includes(b.status);
const destination = (b) =>
  rooms.filter((r) => r.id === b.destination_room_id).map(roomName)[0] ||
  "Без назначения";
function renderPacking() {
  $("#tabs").innerHTML =
    btn("overview", "Обзор", tab === "overview" ? "primary" : "") +
    btn("assistant", "✦ Ассистент", tab === "assistant" ? "primary" : "") +
    btn("scans", "Съёмка", tab === "scans" ? "primary" : "") +
    btn(
      "inventory",
      "Вещи · " + items.length,
      tab === "inventory" ? "primary" : "",
    ) +
    btn(
      "packing",
      "Коробки · " + boxes.length,
      tab === "packing" ? "primary" : "",
    );
  $("#assistant").hidden = tab !== "assistant";
  if (tab === "assistant") renderAssistant();
  $("#scans").hidden = tab !== "scans";
  if (tab === "scans") startScans();
  else stopScans();
  $("#inventory").hidden = tab !== "inventory";
  $("#overview").hidden = tab !== "overview";
  if (tab === "overview") renderPlan();
  $("#packing").hidden = tab !== "packing";
  if (tab !== "packing") return;
  $("#packing").innerHTML =
    `<div class="stack"><div class="row between"><h2>Коробки</h2><div class="row">${btn("refresh", "Обновить", "link")}${btn("newbox", "+ Новая коробка", "primary")}</div></div>
 <input id="findbox" type="search" aria-label="Найти коробку" placeholder="Код коробки, комната или вещь">
 <div class="list" id="results"></div></div>`;
  const search = () => {
    const q = $("#findbox").value.trim().toLowerCase();
    $("#results").innerHTML =
      boxes
        .filter((b) =>
          [
            b.code,
            destination(b),
            ...items
              .filter((i) => b.item_ids.includes(i.id))
              .map((i) => i.name),
          ]
            .join(" ")
            .toLowerCase()
            .includes(q),
        )
        .map(
          (b) =>
            `<article class="entry"><div class="grow"><b>${esc(b.code)} ${b.fragile ? "· Хрупкое" : ""}</b><p class="muted">${esc(destination(b))} · Позиций: ${b.item_ids.length}</p></div><b class="badge">${stages[b.status]}</b>${btn("box", "Открыть", "", b.id)}</article>`,
        )
        .join("") ||
      `<p class="empty muted">${boxes.length ? "Коробка не найдена" : "Создайте коробку и добавьте вещи с решением «Оставить»."}</p>`;
  };
  $("#findbox").oninput = search;
  search();
}
function boxForm(b) {
  openForm(
    b ? b.code : "Новая коробка",
    `<label>Куда доставить<select name="destination_room_id"><option value="">Пока неизвестно</option>${roomOptions(b?.destination_room_id)}</select></label>
 <label class="row"><input type="checkbox" name="fragile" ${b?.fragile ? "checked" : ""}>Хрупкое</label>
 <label>Заметки<textarea name="notes" maxlength="4000">${esc(b?.notes)}</textarea></label>`,
    "Сохранить",
    async (data) => {
      const body = {
        destination_room_id: data.destination_room_id || null,
        fragile: !!data.fragile,
        notes: data.notes || null,
      };
      if (b)
        await api("/boxes/" + b.id, "PATCH", { ...body, version: b.version });
      else await api(base() + "/boxes", "POST", body);
    },
  );
}
async function showBox(id) {
  const b = await api("/boxes/" + id);
  if (project?.id !== b.project_id) await load(b.project_id);
  currentBox = b;
  tab = "packing";
  renderPacking();
  const free = items.filter((i) => i.eligible_for_packing);
  const lines = b.items
    .map(
      (i) =>
        `<div class="row"><b class="grow">${esc(i.name)} × ${i.quantity}</b>${editable(b) ? btn("transfer", "Переложить", "link", i.id) + btn("detach", "Вынуть", "link", i.id) : b.status === "DELIVERED" ? btn("unpack", "Распаковать", "link", i.id) : ""}</div>`,
    )
    .join("");
  const step = steps[b.status];
  const actions = b.events
    .map(
      (e) =>
        `<p>${esc(new Date(e.recorded_at).toLocaleString("ru"))} · ${{ CREATED: "Создана", EDITED: "Изменена", ASSIGNED: "Добавлена вещь", REMOVED: "Вынута вещь", ITEM_UNPACKED: "Распакована вещь" }[e.event] || stages[e.event]}</p>`,
    )
    .join("");
  openForm(
    b.code,
    `<p>${stages[b.status]} · ${esc(destination(b))} ${b.fragile ? "· Хрупкое" : ""}</p><p>${esc(b.notes)}</p>
 <div class="row">${btn("label", "QR-этикетка")}${editable(b) ? btn("editbox", "Изменить") : ""}${b.status === "EMPTY" ? btn("delbox", "Удалить", "danger") : ""}</div>
 ${lines}
 ${editable(b) ? (free.length ? btn("assign", "+ Добавить вещь") : '<p class="muted">Нет свободных вещей. Выберите «Оставить» в каталоге.</p>') : ""}
 ${step ? btn("stage", step[1], "primary") : ""}
 <details><summary>История</summary>${actions}</details>`,
    null,
    null,
  );
}
async function followLabel() {
  const id = location.hash.slice(5);
  history.replaceState(null, "", location.pathname);
  if (!/^[a-f0-9-]{36}$/i.test(id)) throw Error("Некорректная этикетка");
  await showBox(id);
}
window.addEventListener("hashchange", () => {
  if (sessionStorage.token && location.hash.startsWith("#box="))
    run(followLabel);
});
document.addEventListener("click", (e) => {
  const button = e.target.closest("[data-action]");
  if (!button || busy) return;
  const { action, id } = button.dataset;
  const b = currentBox;
  const path = "/boxes/" + b?.id;
  const item = b?.items.find((i) => i.id === id);
  switch (action) {
    case "packing":
    case "overview":
    case "assistant":
    case "scans":
    case "inventory":
      tab = action;
      renderPacking();
      break;
    case "newbox":
      boxForm();
      break;
    case "editbox":
      boxForm(b);
      break;
    case "box":
      run(() => showBox(id));
      break;
    case "delbox":
      openForm("Удалить " + b.code + "?", "", "Удалить", async () => {
        await api(path + "?version=" + b.version, "DELETE");
      });
      break;
    case "label":
      run(async () => {
        const qr = await api(path + "/qr");
        openForm(
          "Этикетка",
          `<div class="label"><strong>MOVIQUBE</strong><img alt="QR-код" src="${esc(qr.image)}"><h2>${esc(b.code)}</h2>${b.fragile ? "ХРУПКОЕ" : ""}</div>${btn("print", "Печать / Сохранить PDF", "primary")}`,
          null,
          null,
        );
      });
      break;
    case "print":
      window.print();
      break;
    case "unpack":
      openForm(
        "Распаковать вещь",
        `<p>${esc(item.name)} × ${item.quantity}</p><label>Где теперь вещь?<select name="room_id"><option value="">Неизвестно</option>${roomOptions(b.destination_room_id)}</select></label>`,
        "Подтвердить",
        async (data) => {
          await api(path + "/items/" + id + "/unpack", "POST", {
            room_id: data.room_id || null,
            version: b.version,
            confirmed: true,
          });
        },
      );
      break;
    case "stage": {
      const [status, title] = steps[b.status];
      openForm(
        title + "?",
        `<p>${b.code} · Позиций: ${b.items.length}</p>${status === "UNPACKED" ? "<p>Новое местоположение всех вещей: " + esc(destination(b)) + "</p>" : ""}`,
        "Подтвердить",
        async () => {
          await api(path + "/events", "POST", {
            status,
            confirmed: true,
            version: b.version,
          });
        },
      );
      break;
    }
    case "detach":
      openForm(
        "Вынуть вещь?",
        `<p>${esc(item.name)} · ${b.code}</p>`,
        "Вынуть",
        async () => {
          await api(path + "/items/" + id + "?version=" + b.version, "DELETE");
        },
      );
      break;
    case "assign":
    case "transfer": {
      const transfer = action === "transfer";
      const options = transfer
        ? boxes.filter((x) => editable(x) && x.id !== b.id)
        : items.filter((x) => x.eligible_for_packing);
      if (!options.length) {
        openForm(
          "Нет свободных коробок",
          "Сначала создайте ещё одну коробку.",
          null,
          null,
        );
        break;
      }
      openForm(
        transfer ? "Переложить вещь" : "Добавить в " + b.code,
        `<label>${transfer ? esc(item.name) + " →" : "Вещь"}<select name="target" required>${options.map((x) => option(x.id, transfer ? x.code : x.name + " × " + x.quantity)).join("")}</select></label>`,
        "Подтвердить",
        async (data) => {
          const target = options.find((x) => x.id === data.target);
          const dest = transfer ? target : b,
            sourceItem = transfer ? item : target;
          await api("/boxes/" + dest.id + "/items", "POST", {
            item_id: sourceItem.id,
            item_version: sourceItem.version,
            version: dest.version,
            ...(transfer ? { from_box_id: b.id, from_version: b.version } : {}),
          });
        },
      );
      break;
    }
  }
});
