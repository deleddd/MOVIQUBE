"use strict";
let conversation = [];
function clearConversation() {
  conversation = [];
}
const cloudWarning =
  "Запрос оплачивается по тарифу OpenAI. Отправить в GPT-6.3 Astra только указанный текст?";
function engineChoice() {
  return `<label class="engine">Модель<select name="engine"><option value="local">Qwen3 · локально</option><option value="gpt" disabled>GPT-6.3 Astra · не настроен</option></select></label><small class="engineState">Проверяем доступность…</small>`;
}
async function checkEngines(container) {
  const status = container.querySelector(".engineState");
  try {
    const info = await api("/assistant/status");
    const option = container.querySelector('[value="gpt"]');
    if (info.gpt_configured) {
      option.disabled = false;
      option.textContent = "GPT-6.3 Astra · платно";
    }
    status.textContent = info.local
      ? "Qwen готова · без платы за запросы"
      : "Qwen запускается или недоступна. Поиск и прогресс работают без модели.";
    const uid = container.querySelector("#aiUser");
    if (uid) uid.value = info.user_id;
  } catch (e) {
    status.textContent = e.message;
  }
}
function selectEngine(container, preview) {
  const engine = container.querySelector('[name="engine"]');
  if (engine.value !== "gpt") return { provider: "local" };
  if (!window.confirm(cloudWarning + "\n\n" + preview)) return null;
  engine.value = "local";
  return { provider: "gpt", paid_consent: true };
}
function messages() {
  const list = $("#messages");
  list.innerHTML = conversation
    .map(
      (pair) =>
        `<div class="question">${esc(pair.question)}</div><div class="answer"><b>${esc(pair.source)}</b><p>${esc(pair.text)}</p></div>`,
    )
    .join("");
  list.scrollTop = list.scrollHeight;
}
function renderAssistant() {
  const panel = $("#assistant");
  panel.innerHTML = `<div class="assistantLayout">
 <section class="chat stack">
 <div class="row between"><h2>Помощник по переезду</h2>${btn("clearChat", "Очистить", "link")}</div>
 <div id="messages" role="log"></div>
 <div class="row prompts">${["Мой прогресс", "Как упаковать посуду?", "Что взять в первый день?"].map((q) => btn("prompt", q, "", q)).join("")}</div>
 <form id="ask" class="stack"><label>Ваш вопрос<textarea name="question" rows="3" maxlength="800" required placeholder="Где чайник?"></textarea></label>
 <div class="row between">${engineChoice()}<button class="primary">Спросить →</button></div><p role="status" id="replyStatus"></p></form></section>
 <aside class="guide stack"><h2>Что можно спросить</h2><p><b>Где моя вещь?</b><br>Начните с «Где» и добавьте название. Место и номер коробки берутся из каталога.</p>
 <p><b>Мои задачи</b><br>Покажу прогресс и до пяти доступных задач.</p>
 <p><b>Совет по переезду</b><br>Модель отвечает на общие вопросы и не изменяет данные. Проверяйте её советы.</p>
 <small>История хранится в памяти вкладки до перезагрузки или смены проекта. Qwen учитывает предыдущий вопрос. GPT получает только текущий текст после подтверждения.</small>
 <details><summary>Настройка GPT</summary><p>Для платного режима задайте на сервере OPENAI_API_KEY и MOVIQUBE_AI_USER_ID. Не отправляйте ключ в чат.</p><label>Ваш идентификатор<input readonly id="aiUser"></label></details></aside></div>`;
  messages();
  checkEngines(panel);
  const form = $("#ask"),
    input = form.elements.namedItem("question");
  panel.querySelector('[data-action="clearChat"]').onclick = () => {
    clearConversation();
    messages();
    input.value = "";
  };
  panel.querySelectorAll('[data-action="prompt"]').forEach(
    (button) =>
      (button.onclick = () => {
        input.value = button.dataset.id;
        input.focus();
      }),
  );
  form.onsubmit = (e) => {
    e.preventDefault();
    const question = input.value.trim();
    if (!question || busy) return;
    const config = selectEngine(form, question);
    if (!config) return;
    const feedback = $("#replyStatus");
    run(async () => {
      feedback.textContent = "Готовлю ответ…";
      try {
        const last = conversation.at(-1);
        const previous =
          config.provider === "local" && last?.source === "Qwen3 1.7B"
            ? last.question
            : null;
        const result = await api(base() + "/assistant", "POST", {
          ...config,
          question,
          previous,
        });
        conversation = [...conversation.slice(-19), { question, ...result }];
        messages();
        input.value = "";
      } finally {
        feedback.textContent = "";
      }
    });
  };
}
function setupListingAI(item, attributes, field) {
  const section = $("#draftAI");
  checkEngines(section);
  section.querySelector("button").onclick = () => {
    const config = selectEngine(section, attributes);
    if (!config) return;
    const preview = $("#draftSuggestion");
    run(async () => {
      preview.textContent = "Готовлю вариант…";
      try {
        const result = await api("/items/" + item.id + "/assistant", "POST", {
          ...config,
          version: item.version,
        });
        preview.innerHTML = `<b>${esc(result.source)}</b><p class="listingText">${esc(result.text)}</p>${btn("insertListing", "Вставить в форму", "link")}`;
        preview.querySelector("button").onclick = () => {
          field.value = result.text;
          preview.replaceChildren();
          field.focus();
        };
      } catch (e) {
        preview.replaceChildren();
        throw e;
      }
    });
  };
}
