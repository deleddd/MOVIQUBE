"use strict";
let scanID,
  activeRoom,
  scanTimer,
  scanGeneration = 0,
  proposals = [],
  uploading = false,
  halt = false;
function stopScans() {
  scanGeneration++;
  clearTimeout(scanTimer);
}
function resetScans() {
  stopScans();
  scanID = null;
  proposals = [];
}
function scanError(e) {
  const el = $("#scanError");
  if (el)
    el.textContent =
      e instanceof TypeError
        ? "Связь прервана. Выберите тот же файл, чтобы продолжить."
        : e.message;
}
async function startScans() {
  stopScans();
  const generation = scanGeneration;
  const container = $("#scans");
  container.innerHTML = `<div class="stack"><div class="row between"><h2>Съёмка комнаты</h2>${btn("refresh", "Обновить", "link")}</div>
 <div class="row">${rooms.length ? `<select class="grow" id="scanRoom" aria-label="Комната для съёмки">${roomOptions()}</select>${btn("newScan", "+ Новый сеанс", "primary")}` : "<p>Сначала добавьте дом и комнату выше.</p>"}</div>
 <p class="error" role="alert" id="scanError"></p><div id="sessionBody">Загрузка…</div></div>`;
  try {
    const sessions = await all(base() + "/sessions");
    if (generation !== scanGeneration) return;
    const active = sessions.find((s) => s.id === scanID) || sessions[0];
    if (!active) {
      $("#sessionBody").textContent = rooms.length
        ? "Выберите комнату и создайте первый сеанс."
        : "";
      return;
    }
    scanID = active.id;
    activeRoom = active.room_id;
    $("#scanRoom").value = activeRoom;
    $("#sessionBody").innerHTML =
      `<div class="stack"><label>Сеанс<select id="scanSession">${sessions.map((s) => option(s.id, roomName(rooms.find((r) => r.id === s.room_id)) + " · " + new Date(s.created_at).toLocaleString("ru"), scanID)).join("")}</select></label><div id="scanFiles"></div><div id="scanResults" class="stack"></div></div>`;
    $("#scanSession").onchange = (e) => {
      scanID = e.target.value;
      startScans();
    };
    drawInputs(active);
    await poll(generation);
  } catch (e) {
    if (generation === scanGeneration) scanError(e);
  }
}
function drawInputs(s) {
  $("#scanFiles").innerHTML =
    `<div class="stack scanPanel"><div class="row between"><b>${s.paused ? "Сеанс приостановлен" : "Фото и видео"}</b>${btn("pauseScan", s.paused ? "Продолжить" : "Пауза", "", s.paused ? "resume" : "pause")}</div>
 ${
   s.paused
     ? "Выберите «Продолжить», затем повторно выберите незавершённый файл."
     : `<p>Снимите комнату целиком, затем крупно отдельные вещи. Для содержимого шкафов откройте дверцы.</p>
 <small>JPEG, PNG, WebP, MP4, MOV или WebM до 64 МиБ. Проверяем до 12 кадров за первые 24 секунды. Исходники сохраняются на сервере проекта без автоматического удаления. Не загружайте личные документы.</small>
 <div class="row"><label class="picker">Выбрать файлы<input type="file" id="files" multiple accept="image/jpeg,image/png,image/webp,video/mp4,video/quicktime,video/webm"></label>
 <label class="picker">Сделать фото<input type="file" accept="image/*" capture="environment"></label>
 <label class="picker">Снять видео<input type="file" accept="video/*" capture="environment"></label></div>`
 }
 <div id="uploadState" role="status"></div></div>`;
  document
    .querySelectorAll("#scanFiles input")
    .forEach((input) => (input.onchange = () => sendFiles([...input.files])));
}
async function sendFiles(files) {
  if (!files.length || uploading || busy) return;
  const sid = scanID;
  clearTimeout(scanTimer);
  scanGeneration++;
  uploading = true;
  halt = false;
  $("#scanError").textContent = "";
  const state = $("#uploadState");
  state.innerHTML = `<span>Подготовка…</span><progress max="1"></progress>${btn("stopUpload", "Приостановить")}`;
  const controls = [
    ...document.querySelectorAll("main button,main input,main select"),
  ].filter((el) => el.dataset.action !== "stopUpload" && !el.disabled);
  controls.forEach((el) => (el.disabled = true));
  try {
    for (const file of files) {
      if (halt) break;
      if (!file.size || file.size > 64 * 1048576)
        throw Error("Размер файла должен быть от 1 байта до 64 МиБ.");
      if (!crypto.subtle)
        throw Error("Для загрузки требуется HTTPS или localhost.");
      const hash = await crypto.subtle.digest(
        "SHA-256",
        await file.arrayBuffer(),
      );
      const sha256 = [...new Uint8Array(hash)]
        .map((n) => n.toString(16).padStart(2, "0"))
        .join("");
      const path = "/sessions/" + sid + "/media";
      let m = await api(path, "POST", {
        sha256,
        kind: file.type.startsWith("video/") ? "video" : "photo",
        size: file.size,
      });
      while (m.received < file.size && !halt) {
        state.querySelector("span").textContent =
          file.name + " · " + Math.round((m.received * 100) / file.size) + "%";
        state.querySelector("progress").value = m.received / file.size;
        m = await api(
          path + "/" + m.id + "?offset=" + m.received,
          "PUT",
          file.slice(m.received, m.received + 1048576),
        );
      }
    }
    if (halt) await api("/sessions/" + sid + "?paused=true", "PATCH");
    if (scanID === sid) await startScans();
  } catch (e) {
    scanError(e);
    state.replaceChildren();
    document
      .querySelectorAll("#scanFiles input")
      .forEach((i) => (i.value = ""));
  } finally {
    controls.forEach((el) => (el.disabled = false));
    uploading = false;
  }
}
const mediaStatus = {
  uploading: "Выберите тот же файл для продолжения",
  queued: "В очереди",
  processing: "Обработка",
  completed: "Проверено",
  failed: "Ошибка обработки. Проверьте формат или повторите попытку.",
};
async function poll(generation) {
  if (generation !== scanGeneration) return;
  try {
    const sid = scanID;
    const s = await api("/sessions/" + sid);
    if (generation !== scanGeneration) return;
    const results = await all("/sessions/" + sid + "/proposals");
    if (generation !== scanGeneration) return;
    proposals = results;
    const pending = results.filter((p) => !p.decision);
    const running = s.media.some(
      (m) => m.state === "processing" || (!s.paused && m.state === "queued"),
    );
    $("#scanResults").innerHTML =
      `<div class="list">${s.media.map((m, i) => `<div class="entry"><div class="grow"><b>${m.kind === "photo" ? "Фото" : "Видео"} №${i + 1} · ${Math.floor((m.received * 100) / m.size)}%</b><p>${mediaStatus[m.state]}${m.frames ? " · Кадров: " + m.frames : ""}</p><p class="danger">${esc(m.warnings.join(" "))}</p></div>${m.state === "failed" && !s.paused ? btn("retryScan", "Повторить", "", m.id) : ""}</div>`).join("") || '<p class="empty">Добавьте фото или видео.</p>'}</div>
 <h2>Проверка · ${pending.length}</h2><p class="muted">Оценка модели не гарантирует точность. Одна вещь может попасть в несколько кадров. Свяжите повтор с записью в каталоге.</p>
 <div class="list">${pending.map((p) => `<article class="entry"><img width="96" height="90" alt="Фрагмент кадра" src="data:image/jpeg;base64,${p.crop}"><div class="grow"><b>${esc(p.name)} · ${Math.round(p.score * 100)}%</b><p>Файл №${s.media.findIndex((m) => m.id === p.media_id) + 1} · ${p.time_ms / 1000} с</p>${p.score < 0.55 ? '<small class="danger">Низкая уверенность</small>' : ""}</div>${btn("reviewScan", "Проверить", "", p.id)}</article>`).join("") || `<p class="empty">${running ? "Идёт обработка…" : results.length ? "Все предложения проверены." : s.media.some((m) => m.state === "completed") ? "Предметы не найдены. Попробуйте снять крупнее или добавьте вещь вручную." : "Нет предложений"}</p>`}</div>`;
    if (running) scanTimer = setTimeout(() => poll(generation), 1800);
  } catch (e) {
    if (generation === scanGeneration) scanError(e);
  }
}
function reviewScan(p) {
  const path = "/sessions/" + scanID + "/review/" + p.id;
  const entry = (n) =>
    `<div class="stack scanPart">${field("name" + n, "Название", n ? "" : p.name)}${field("quantity" + n, "Количество", 1, "type=number min=1 max=999999 required")}<label>Комната<select name="room${n}">${roomOptions(activeRoom)}</select></label></div>`;
  let count = 1;
  openForm(
    "Проверка вещи",
    `<img class="crop" src="data:image/jpeg;base64,${p.crop}" alt="Фрагмент кадра"><div class="row">${btn("rejectScan", "Отклонить", "danger")}${items.length ? btn("linkScan", "Уже в каталоге") : ""}</div><div id="parts">${entry(0)}</div>${btn("splitScan", "+ Разделить на несколько вещей", "link")}`,
    "Добавить в каталог",
    async (values) => {
      const entries = Array.from({ length: count }, (_, n) => ({
        name: values["name" + n],
        quantity: Number(values["quantity" + n]),
        room_id: values["room" + n],
      }));
      await api(path, "POST", { action: "confirm", entries });
    },
  );
  $('[data-action="splitScan"]').onclick = (e) => {
    $("#parts").insertAdjacentHTML("beforeend", entry(count++));
    if (count === 20) e.target.disabled = true;
  };
  $('[data-action="rejectScan"]').onclick = () =>
    openForm("Отклонить предложение?", esc(p.name), "Отклонить", async () => {
      await api(path, "POST", { action: "reject" });
    });
  if (items.length)
    $('[data-action="linkScan"]').onclick = () =>
      openForm(
        "Связать с вещью",
        `<label>Запись каталога<select required name="existing"><option value="">Выберите вещь</option>${items.map((i) => option(i.id, i.name + " · " + (rooms.find((r) => r.id === i.room_id)?.name || "Без комнаты"))).join("")}</select></label>`,
        "Связать без создания копии",
        async (data) => {
          await api(path, "POST", { action: "link", item_id: data.existing });
        },
      );
}
document.addEventListener("click", (e) => {
  const button = e.target.closest("[data-action]");
  if (!button || busy) return;
  const { action, id } = button.dataset;
  switch (action) {
    case "newScan":
      run(async () => {
        scanID = (
          await api("/rooms/" + $("#scanRoom").value + "/sessions", "POST")
        ).id;
        await startScans();
      });
      break;
    case "pauseScan":
      run(async () => {
        await api(
          "/sessions/" + scanID + "?paused=" + (id === "pause"),
          "PATCH",
        );
        await startScans();
      });
      break;
    case "stopUpload":
      halt = true;
      break;
    case "reviewScan":
      reviewScan(proposals.find((p) => p.id === id));
      break;
    case "retryScan":
      run(async () => {
        await api("/sessions/" + scanID + "/media/" + id + "/retry", "POST");
        await startScans();
      });
      break;
  }
});
