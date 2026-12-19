"use strict";
function listingEditor(item, action) {
  const attributes = [
    item.name,
    item.category,
    item.brand,
    item.model,
    item.condition,
    "Количество: " + item.quantity,
  ]
    .filter(Boolean)
    .join(" · ");
  openForm(
    "Черновик объявления",
    `<p>${esc(attributes)}</p><div id="draftAI" class="stack">${engineChoice()}${btn("generateListing", "Предложить текст")}<small>Проверьте факты перед сохранением.</small><div id="draftSuggestion" role="status"></div></div><label>Текст объявления<textarea name="text" rows="8" required maxlength="4000">${esc(action.listing_text ?? "Продаю: " + attributes)}</textarea></label>${btn("copyDraft", "Скопировать текст", "link")}<small>Сохранение не публикует объявление. Разместите его на выбранной площадке и отдельно подтвердите публикацию.</small>`,
    "Сохранить черновик",
    async (data) => {
      await api("/items/" + item.id + "/listing", "PATCH", {
        version: item.version,
        text: data.text,
      });
    },
  );
  const field = modal.elements.namedItem("text");
  setupListingAI(item, attributes, field);

  $('[data-action="copyDraft"]').onclick = async (e) => {
    const button = e.target;
    try {
      await navigator.clipboard.writeText(field.value);
      button.textContent = "Скопировано";
    } catch {
      field.select();
      button.textContent = "Скопируйте выделенный текст вручную";
    }
  };
}
