// Cloud model fields, shared by the wizard and Settings. The only provider is OpenRouter: one key,
// many models. The key and model are checked with OpenRouter before they are saved.
import { api } from "./api.js";
import { h, field } from "./ui.js";

export function cloudFields(cloud, models, { saved = false } = {}) {
  const list = h("datalist", { id: "cloud-models" }, models.map(([id, label]) => h("option", { value: id }, label)));
  return [
    h("p", { class: "hint" }, "Fungo uses ", h("a", { class: "ext", href: "https://openrouter.ai", target: "_blank", rel: "noopener" }, "OpenRouter"),
      ": one key gives you models from Anthropic, OpenAI, Google and others, paid per use from your credit. ",
      "Chats sent to the cloud pass through OpenRouter and the model's provider. ",
      h("a", { class: "ext", href: "https://openrouter.ai/keys", target: "_blank", rel: "noopener" }, "Create a key")),
    field("OpenRouter API key", h("input", { type: "password", autocomplete: "off", value: "", placeholder: saved ? "Saved (type to replace)" : "sk-or-…",
      onInput: (e) => { cloud.api_key = e.target.value; } })),
    field("Model", h("input", { list: "cloud-models", value: cloud.model || "", autocomplete: "off", spellcheck: "false",
      onInput: (e) => { cloud.model = e.target.value.trim(); } }), "Pick a suggestion or paste any model id from openrouter.ai/models."),
    list,
  ];
}

// Returns null when the key and model work, otherwise the message to show.
export async function checkCloud(cloud, headers = {}) {
  const r = await api("/api/cloud/check", { method: "POST", body: { api_key: cloud.api_key || "", model: cloud.model || "" }, headers });
  return r.ok ? null : r.error;
}
