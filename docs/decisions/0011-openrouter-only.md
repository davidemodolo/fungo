# 0011: OpenRouter as the only cloud provider

Status: accepted. Narrows ADR 0002.

## Context
The cloud model is optional and used only for chat (fallback, or chosen per conversation). The
first version offered presets for Anthropic, OpenAI and OpenRouter plus any OpenAI compatible URL.
That is four forms to explain, four ways to fail, and a base URL field few people understand.
Fungo is set up by its owner alone, so the setup must be one key and one choice.

## Decision
- OpenRouter is the only cloud provider. One key gives access to models from Anthropic, OpenAI,
  Google, Qwen, DeepSeek and others, paid per use from a prepaid credit.
- Settings keep only `enabled`, `model`, `api_key`, `fallback`; keys of older versions
  (`provider`, `base_url`) are dropped when read. The base URL is `CLOUD_BASE_URL` in the
  environment (default `https://openrouter.ai/api/v1`), changed only by tests.
- The default model is `anthropic/claude-haiku-5.5`, cheap and good with tools and images; the form
  suggests a few others, including `qwen/qwen4-35b-a3b`, the same model as the local one, for a
  cheap fallback that behaves alike, and Sonnet for harder questions.
- Cloud requests send `max_tokens` (4096): without it OpenRouter reserves the model's whole output
  window against the credit and refuses small balances with 402. Cloud errors (401, 402, 429)
  become sentences the user can act on.
- The key and the model are checked before saving: `GET /key` (refused key), `GET /models` (the
  model exists and supports tools, which chat needs for mail and calendar).
- Requests carry `X-Title: Fungo` and no other identifying header.

## Privacy
Chats sent to the cloud pass through OpenRouter and then the model's provider. Background work
never does (ADR 0002). OpenRouter's privacy settings let the owner exclude providers that train on
prompts or keep them; the README points there.

## Rejected
- Keeping direct providers next to OpenRouter: more forms and tests for a feature that is optional.
- A local proxy (LiteLLM): see ADR 0002.

## Consequences
One more party in the path of cloud chats, and a small OpenRouter fee on the credit. Exit: the
router speaks the OpenAI API, so `CLOUD_BASE_URL` can point at any compatible endpoint (a provider
or a LiteLLM proxy) without code changes.
