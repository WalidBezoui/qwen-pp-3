# DeepSeek Compatibility — Deep Research & Architectural Design

> Status: DESIGN ONLY — No implementation  
> Target version: v1.8 (from v1.7)  
> Date: 2026-07-21  
> Goal: Make Qwen-PP compatible with **DeepSeek** (chat.deepseek.com) in addition to Qwen (chat.qwen.ai), without violating its core invariants.

---

## 1. Current Architecture Map (as-is v1.7)

**Daemon (smart):**
- `config.py` : `Config` with System, Auth, Firewall, Sandbox, etc. No brain provider concept.
- `web_brain/prompt_builder.py` : builds prompt = preamble (`[Qwen-PP Protocol v1.7]` + run_id + nonce + task) + interpolated skill + memory + tool list + safety.
  - Preamble hard-coded, provider-agnostic but branded Qwen-PP.
- `web_brain/parser.py` : `ParserStrategies` — 3 strategies:
  1. `strict_nonce_tagged_json` extracts balanced `{...}` containing `tool` or `nonce`.
  2. `fenced_json_tool` looks inside ```json fences.
  3. `json_repair` fixes missing quotes/trailing commas.
  - Also `strip_ab_comparison` removes A/B comparison UI artifacts, `clean_line_numbers`.
  - Nonce validation at parse level.
- `web_brain/session_health.py` : checks login wall / challenge banner / rate limit via adapter methods.
- `server.py` : WebSocket endpoint `ws://127.0.0.1:8765/ws` — handles `create_run`, `cancel_run`, `manual_relay`, `response_observed`. Multi-part detection regex `ACK.*PART|PART \d+ OF/\d+` already generic.
- `tools/registry.py` : Tool execution dispatch, workspace resolution via `QPP_WORKSPACE` or `.qpp.yaml`.
- `state_machine.py` : Brain-agnostic.

**Extension (dumb relay):**
- `wxt.config.ts` : `matches` only `https://chat.qwen.ai/*`, `host_permissions` same.
- `lib/dom-adapter.ts` : Single class `QwenDomAdapter` implements `DomAdapter`:
  - `SELECTOR_CONFIGS` with 6 strategies but all tuned for Qwen.
  - `findTextarea()` collects all visible textarea / contenteditable candidates, prefers last.
  - `findSendButton()` searches near textarea, global fallbacks.
  - `readResponseText()` scans `[data-message-author-role='assistant']`, `.message:last-child`, `.markdown-body` — with A/B card fix.
  - `observeResponse()` via MutationObserver + polling.
  - `injectPrompt()` via execCommand + native setter + events.
- `entrypoints/content.ts` : 
  - Hard-coded `matches: ['https://chat.qwen.ai/*']`.
  - Hard-coded system prompt with 5 demo tasks (list_files, read README, etc) — **bypasses daemon prompt builder** (Phase 0.5 spike artifact). Should be removed in production.
  - Multi-chunk splitting logic (>3000 chars) with formatted `MULTI-PART TRANSMISSION: PART x OF y`.
  - Auto-send scheduling with stop conditions (challenge, login wall, rate limit toast `.ant-message-error`, parse errors >=2, budget).
  - Sidebar UI injected via Shadow DOM: DISARMED/ARMED, Turn counter, Auto-send badge, Manual relay fallback.
- `entrypoints/background.ts` :
  - Reconnects WS, forwards daemon messages (`parsed_response`, `tool_result`, `final_answer`, etc) to bound tab + all `chat.qwen.ai` tabs + active tab.
  - `start_run` → sends `create_run` to daemon, stores `boundTabId`, `runId`, `nonce`.
  - `response_observed` → forwards observed DOM text to daemon.
- `lib/ws.ts` : simple reconnect loop to `ws://127.0.0.1:8765/ws`.

**Invariants (non-negotiables) that must stay:**
1. Brain only via web UI, no daemon direct API calls to Qwen **nor DeepSeek**.
2. Extension stays dumb: no parsing, no policy, no execution, no secret storage.
3. Daemon owns all smart logic.
4. Interceptor disarmed by default.
5. One active run, one bound tab per run, first-tab-wins.
6. Manual relay uses same parser path.
7. Outbound firewall mandatory.
8. Tool metadata source of truth, policy = overrides + hard denies.
9. Event sourced in SQLite.
10. Dangerous actions require approval by default.
11. Sandbox default, local fallback disabled by default.

**Current couplings preventing multi-brain:**
- Hard-coded `chat.qwen.ai` in 3 places + docs.
- No provider abstraction; `QwenDomAdapter` is the only adapter.
- Prompt builder has Qwen-PP branding but no provider field.
- Parser doesn't handle `<think>` tags (DeepSeek R1) nor DeepSeek specific artifacts.
- `session_health` relies on adapter but adapter selectors are Qwen-only.
- Server logs/ws traffic log not provider-aware.
- Docs/SECURITY only mentions Qwen ToS.

---

## 2. DeepSeek Web — Research from All Angles

### 2.1 Product facts
- URL: `https://chat.deepseek.com/` — primary, also `www` variant.
- Free tier: chat with DeepSeek-V3 and DeepSeek-R1 (DeepThink) toggle.
- Auth: email / Google login; no API key required for web chat.
- ToS: Different from Qwen; requires separate verification warning like Qwen.
- No official tool calling API in free web; requires same prompting trick as Qwen.

### 2.2 DOM Differences (inferred + mitigation)
**We don't have live DOM dump, so design must be resilient, not hard-coded to one selector.**

Typical patterns observed in community tooling (Capsule Hub extension, etc):
- Input: `textarea` with placeholder like `Message DeepSeek` or `Ask DeepSeek`, often `id="chat-input"` or class `chat-input`, sometimes `contenteditable` DIV.
- Send: button near input with SVG arrow, `aria-label` containing "Send".
- Response: assistant messages with class `ds-message`, `markdown-body`, or `data-role="assistant"`. R1 mode wraps chain-of-thought in collapsible block.
- Streaming indicator: stop button similar.
- Modals: login wall `.login-modal`, `.ds-login`, challenge not common but rate-limit toast may say `Server busy` or `Too many requests`.
- DeepThink toggle: button with text `DeepThink` / `R1`.

**Therefore we need strategy, not single selector:**
- Keep BaseDomAdapter with generic fallback logic (existing Qwen logic already somewhat generic).
- Provider-specific overrides add extra selectors and text heuristics.

### 2.3 Prompting Quirks DeepSeek
- **Thinking:** R1 mode emits `<think> ... </think>` or similar before final answer. If we ask for JSON tool call, model may emit reasoning then JSON. Our current `extract_balanced_json_objects` already extracts last balanced object, so can survive reasoning prefix — but we must instruct: JSON must be outside thinking block, or instruct to put final JSON after `</think>`.
- **Tool calling style:** DeepSeek is **more obedient** to JSON-only instructions than Qwen? Actually DeepSeek often adds explanation before JSON. Must stress: "Output ONLY single JSON object, nothing else. If you need to think, do it inside <think> but final output must be JSON alone."
- **System prompting:** DeepSeek tends to ignore long preambles unless explicit. Need provider-specific preamble suffix.
- **Multi-part ACK:** DeepSeek may phrase ACK differently: "Received part 1/3, please continue." Our regex already case-insensitive but must train via prompt instruction to output exactly `ACK PART x/y`.
- **Rate limits:** DeepSeek free has known `Server busy, try again later`. Should be added to `detect_health` and auto-send stop conditions.

### 2.4 Security & Auto-send
- Same auto-send risks apply: randomized jitter for load smoothing, never for evasion, explicit opt-in, visible indicator, easy pause.
- DeepSeek ToS also must be warned: scraping / automation may violate ToS.
- No direct API calls — same invariant.

### 2.5 UX Expectations
- User may want to pick brain at start-run time, or auto-detect from open tab.
- Sidebar should show current brain: `Qwen` vs `DeepSeek`.
- If user opens DeepSeek tab and clicks Start Run while run expects Qwen, we need to either auto-switch provider or warn.

---

## 3. Design Principles for v1.8 Multi-Brain

1. **Registry, not branching:** Introduce `BrainProviderRegistry` both daemon and extension. New brains added by adding a file + config, not by touching core loop.
2. **Adapter pattern:** `DomAdapter` becomes interface, `BaseDomAdapter` implements generic visibility, injection, observation; `QwenDomAdapter` and `DeepSeekDomAdapter` inherit + override selectors.
3. **Provider-aware but backward compat:** Default provider remains `qwen`. If config lacks `brain_provider`, fallback to qwen → no break.
4. **Keep dumb relay dumb:** Extension never parses tool calls; it only reads raw text and forwards. Provider detection is allowed (URL parsing, selector strategy choice) — still dumb per spec (read DOM, detect UI states).
5. **Prompt builder pluggable:** New `providers/` package provides per-provider `prompt_modifiers`: header, footer, thinking handling instruction, ack instruction.
6. **Parser hardening:** Add `clean_thinking_tags` step before JSON extraction, generic enough to handle `<think>`, `<thought>`, `</think>` artifacts.
7. **Version bump:** Protocol `1.7 -> 1.8` includes optional `provider` field in preamble and WS messages. Old manual relay packet without provider still accepted.
8. **Least privilege host_permissions:** Manifest lists both providers explicitly, not `<all_urls>`.
9. **No rename forced:** Keep repo name `qwen-pp` internally, but docs refer to `QPP` or `Qwen-PP (multi-brain)` to avoid breaking existing tooling. Config `.qpp.yaml` remains but supports `brain` key. Long term could rename to `qwen-pp / deepseek-pp` umbrella as `brain-pp`.

---

## 4. Detailed Architecture Proposal

### 4.1 Daemon Side — New Module `qpp_daemon/web_brain/providers/`

```
daemon/qpp_daemon/web_brain/providers/
  __init__.py       # registry facade
  base.py           # abstract class BrainProvider
  qwen.py           # QwenProvider
  deepseek.py       # DeepSeekProvider
  registry.py       # get_provider(id), detect_from_url(url), list_providers()
```

**Base class (Python pseudo):**
```python
@dataclass
class SelectorSet:
    textarea: list[str]
    send_button: list[str]
    stop_button: list[str]
    response_container: list[str]
    copy_button: list[str]
    login_wall: list[str]
    challenge_banner: list[str]
    rate_limit_indicators: list[str]

@dataclass
class PromptQuirks:
    header_note: str               # e.g. "You have DeepThink R1 enabled..."
    json_instruction: str          # strict JSON-only instruction
    thinking_wrapper_handling: str # "Place JSON OUTSIDE <think>...</think>"
    ack_instruction: str
    footer_safety: str

class BrainProvider:
    id: str                        # "qwen" | "deepseek"
    display_name: str
    origins: list[str]             # ["https://chat.qwen.ai", "https://chat.deepseek.com"]
    match_patterns: list[str]      # for extension manifest
    tos_url: str
    tos_verification_required: bool
    selectors: SelectorSet
    prompt_quirks: PromptQuirks
    auto_send_defaults: dict       # min_delay, max_delay per provider (DeepSeek maybe larger)
    health_phrases: dict           # rate_limit phrases, login phrases

    def build_preamble(self, run_id, nonce, task, protocol_version) -> str:
        # includes Provider field
    def clean_response_text(self, raw: str) -> str:
        # strip provider-specific wrappers, e.g. <think> blocks for logging but preserve JSON extraction robustness
```

**QwenProvider:**
- origins: `https://chat.qwen.ai`
- selectors: current Qwen selectors + existing.
- prompt_quirks: current behavior + maybe minimal thinking handling (Qwen also has <think>).
- health_phrases: `["rate limit", "too many requests"]`
- tos_url: `https://chat.qwen.ai/tos`

**DeepSeekProvider:**
- id: `deepseek`
- display_name: `DeepSeek`
- origins: `https://chat.deepseek.com`, `https://www.chat.deepseek.com`
- selectors (initial best-guess, refined after live inspection):
  - textarea: `["textarea[placeholder*='Message DeepSeek' i]", "textarea[placeholder*='Ask DeepSeek' i]", "[data-testid='chat-input']", "textarea#chat-input", "[contenteditable='true'][role='textbox']"]`
  - send: `["button[aria-label*='Send' i]", "[data-testid='send-button']", "button:has(svg):near(textarea)"]` + generic.
  - response: `["[data-role='assistant']", ".ds-message--assistant", ".message-assistant", ".markdown-body"]`
  - login_wall: `[".login-modal", "[data-testid='login-modal']", "button:has-text('Log in')"]`
  - challenge: rarely, but include generic.
  - rate_limit: text selectors `.ds-toast-error`, `.ant-message-error` plus phrase `["server busy", "too many requests", "rate limit", "try again later"]`
- prompt_quirks:
  - header_note: `You are powered by DeepSeek. Your thinking can be inside <think> tags, but final output must be after.`
  - json_instruction: `CRITICAL: Your ENTIRE final output must be ONE valid JSON object with 'tool', 'parameters', 'nonce' keys. No explanation outside JSON. If you reasoned, finish reasoning then output JSON alone.`
  - ack_instruction: `For multi-part, respond EXACTLY: ACK PART x/y`
  - thinking handling: instruction to put tool JSON outside thinking.
- auto_send_defaults: min_delay 5 sec, max_delay 60 sec but maybe 8-90 for DeepSeek due to stricter limits.
- tos_url: `https://www.deepseek.com/terms`

**Registry:**
```python
PROVIDERS = {"qwen": QwenProvider(), "deepseek": DeepSeekProvider()}
def get_provider(id): ...
def detect_from_origin(url): matches origin
def list_providers(): ...
```

### 4.2 Config Changes `daemon/qpp_daemon/config.py`

Add new model `BrainProviderConfig`:
```python
class BrainProviderConfig(BaseModel):
    default: str = "qwen"  # qwen | deepseek
    supported: list[str] = ["qwen", "deepseek"]
    auto_detect: bool = True
    verify_tos: bool = True
```

Add to `Config`:
`brain: BrainProviderConfig = Field(default_factory=BrainProviderConfig)`

Migration: old configs without `brain` → defaults to qwen, no break.

Also update `SystemConfig.protocol_version` default to `1.8`.

`.qpp.yaml` top-level optionally gets:
```yaml
brain:
  default: deepseek
  auto_detect: true
sandbox:
  ...
```

### 4.3 Prompt Builder `web_brain/prompt_builder.py`

New signature:
```python
def build_prompt(run_id, task, skill_prompt="", memory_items=None, available_tools=None, provider_id="qwen") -> dict
```

Steps:
1. Get provider via registry.
2. `nonce = generate_nonce()`
3. `preamble = provider.build_preamble(...)` → now includes:
```
[QPP Protocol v1.8]
Run ID: ...
Nonce: ...
Provider: deepseek   # NEW
Task: ...
---
```
4. Build context then skill interpolation.
5. Append `provider.prompt_quirks.header_note`, `json_instruction`, `thinking_wrapper_handling`.
6. Tools text same.
7. Safety rules = base + provider-specific footer.
8. Return dict with `provider: provider_id`.

Backward compat: if provider missing, treat as qwen.

### 4.4 Parser `web_brain/parser.py`

Add new cleaning steps:

- `clean_thinking_tags(text)`: remove `<think>...</think>` for JSON extraction focus, but keep original copy for logging. Should handle nested? Simple regex `re.sub(r"<think>.*?</think>", "", text, flags=DOTALL|IGNORECASE)`. Also `<thought>` and maybe DeepSeek's private markers `◁think▷`.
- Update `strip_ab_comparison` to also call `clean_thinking_tags`? Actually better: parse pipeline:
  `strip_ab_comparison → clean_unicode_whitespace → clean_thinking_tags → clean_line_numbers → extract_balanced_json_objects`.

- For deepseek, final answer may still have thinking tags — we want to strip when treating as final_answer (no tool). So `normalize_final_answer` should strip.

- Add provider param to `parse(text, expected_nonce, provider_id=None)` so future quirks can branch, but initially all share same steps.

- New error code `ThinkingTagStrip` not needed.

### 4.5 Session Health `web_brain/session_health.py`

Signature becomes `detect_health(adapter, provider_id)` or `detect_health(raw_response, adapter)`. Provider gives extra rate_limit phrases.

Implementation: if provider is deepseek, also check for "server busy" phrase.

Adapter still provides `findLoginWall()` etc — those implementations are provider-specific.

### 4.6 Server `server.py`

WS message `create_run` now accepts optional `provider`:
```json
{"type":"create_run", "provider":"deepseek", "origin":"https://chat.deepseek.com"}
```
Daemon validates provider in supported list, stores in run state (DB model will add column? In v1.7 runs table maybe already has? Check `db/models.py`).

Similarly forward `run_created` includes provider.

When forwarding `response_observed`, include provider.

Run timeline events log provider.

`list_runs` etc show provider.

### 4.7 Firewall — mostly unchanged but add provider TOS warning to audit.

### 4.8 Extension Architecture

**New structure:**
```
apps/extension/lib/providers/
  types.ts
  qwen.ts
  deepseek.ts
  registry.ts
  detector.ts

apps/extension/lib/dom-adapter/
  base.ts            # abstract BaseDomAdapter with shared helpers
  qwen.ts            # QwenDomAdapter extends Base
  deepseek.ts        # DeepSeekDomAdapter extends Base
  index.ts           # factory: getAdapterForProvider(id) or detectAdapterFromUrl()
```

**types.ts:**
```ts
export interface BrainProviderDefinition {
  id: 'qwen'|'deepseek';
  displayName: string;
  origins: string[];
  matchPatterns: string[];
  selectorOverrides: Partial<SelectorConfigSet>;
  healthPhrases: {rateLimit: string[], login: string[]};
  tosUrl?: string;
}
export interface SelectorConfigSet {
  textarea: string[];
  sendButton: string[];
  stopButton: string[];
  responseContainer: string[];
  copyButton: string[];
  loginWall: string[];
  challengeBanner: string[];
  rateLimitBanner: string[];
}
```

**detector.ts:**
```ts
export function detectProviderFromUrl(url: string): ProviderId {
  if (url.includes('chat.deepseek.com')) return 'deepseek';
  if (url.includes('chat.qwen.ai')) return 'qwen';
  return 'qwen'; // fallback
}
```

**base.ts:** Extracts current `QwenDomAdapter` generic logic into `BaseDomAdapter implements DomAdapter`:
- `isElementVisible`, `query`, `queryAll`
- `findTextarea()` generic scan + last visible preference
- `injectPrompt`, `clickSend` generic.
- `readResponseText`, `stripAbComparison` etc.
But selectors come from `this.selectors`.

**qwen.ts:** extends Base, provides Qwen-specific selector lists (current lists). Also overrides `readResponseText` with Qwen A/B card fix (already needed).

**deepseek.ts:** extends Base, provides DeepSeek selectors + override:
- `findSendButton`: maybe DeepSeek button has `type="submit"` inside form.
- `isStreaming`: checks for `.ds-stop-button` or `.stop-button`.
- `readResponseText`: looks for `.ds-message-assistant` or `.markdown-body`, plus need to handle thinking collapsible: may need to exclude `<think>` content from final? We strip thinking for tool parsing but keep for UI maybe.
- `stripAbComparison` still generic.
- `cleanThinkingTags` extra.

**Factory `index.ts`:**
```ts
export function adapterFactory(provider: ProviderId): DomAdapter {
  if (provider==='deepseek') return new DeepSeekDomAdapter();
  return new QwenDomAdapter();
}
```

**content.ts changes:**
- Change `matches` to both origins.
- On load: `const provider = detectProviderFromUrl(window.location.href);`
- `let adapter = adapterFactory(provider);`
- Store `currentProvider`.
- When injecting sidebar, show badge: `Provider: ${provider}`.
- Hard-coded demo `systemPrompt` removal — instead request prompt from daemon via WS? Existing flow: background gets `create_run` returns run_id+nonce, but not prompt. We need to change to fetch prompt from daemon? Ideally extension should wait for daemon to send inject packet with prompt text (phase 1 design). For v1.8 fix that: background listens for `inject_prompt` message from daemon containing prompt. In Phase 0.5 spike, content.ts self generates prompt; that should be deprecated. New flow: background → content: `daemon_message` type `inject_prompt` with text. Content then injects. This makes provider handling daemon-driven.
- Update `checkStopConditions()` to use provider health phrases: generic selectors include deepseek rate limit banners.
- Update `splitTextIntoChunks` stays same.
- Update `armInterceptor(runId, nonce, provider, shouldInjectPrompt?)` signature.
- Multi-part formatting stays but uses provider.

**background.ts changes:**
- `chrome.tabs.query` for all known origins: `['https://chat.qwen.ai/*', 'https://chat.deepseek.com/*','https://www.chat.deepseek.com/*']`.
- Add provider to `tab_registered` message.
- When `start_run` from content, forward provider to daemon: `ws.send({type:'create_run', provider})`.
- When storing `boundTabId`, also store `boundProvider`.
- On second tab claiming same run_id, check provider mismatch: if boundProvider != newTabProvider, reject unless user explicitly rebinds (needs confirmation in sidebar).
- Forward `inject_prompt` daemon messages as `daemon_message` to content.

**ws.ts:** unchanged but might need provider field in heartbeat.

**manifest `wxt.config.ts`:**
```ts
host_permissions: [
  "https://chat.qwen.ai/*",
  "https://chat.deepseek.com/*",
  "https://www.chat.deepseek.com/*",
  "http://127.0.0.1/*",
],
content_scripts: matches expanded.
```

**Sidebar `sidebar.tsx` and overlay:** Add provider selector dropdown if `auto_detect=false`, or display auto-detected provider. Show both Qwen and DeepSeek status.

### 4.9 Dashboard

- `apps/dashboard/src/App.tsx` — show active provider per run.
- `endpoints/dashboard.py` — `list_runs` returns provider column.

### 4.10 DB

- `daemon/qpp_daemon/db/models.py` — `Run` table likely has `id`, `status`, etc. Add `provider` column nullable default qwen, migration `versions/xxx_add_provider.py`.

### 4.11 Security & ToS Docs

- Update `README.md`: Quickstart includes both providers, folder structure.
- Add `docs/SECURITY.md` section for DeepSeek ToS.
- Add warning message in `auto_send.py`: generic provider ToS warning.
- `pyproject.toml` description update? optional.
- New file `docs/BRAIN_PROVIDERS.md` describing each provider, selectors, quirks.

### 4.12 Testing & Mocks

- `tests/e2e/qwen-pp-e2e.spec.ts` → rename to `brain-pp-e2e.spec.ts` or create separate `deepseek-e2e.spec.ts` sharing helper.
- Add `daemon/tests/test_providers.py`: test registry, detect_from_origin, qwen/deepseek selectors loaded.
- Add `daemon/tests/test_parser_deepseek.py`: tests stripping `<think>` tags, mixed reasoning+JSON, final answer with thinking.
- Add `daemon/tests/test_prompt_builder_provider.py`: ensures prompt includes Provider field and provider-specific quirk instructions.
- Mock pages: `apps/extension/.output/mock-qwen.html` already exists? Create `mock-deepseek.html` with minimal structure mimicking DeepSeek DOM for extension tests.
  - Must have textarea placeholder `Message DeepSeek`, assistant response containers, stop button, login wall simulation.

### 4.13 Versioning Steps

- Bump `pyproject.toml` version `1.0.0 -> 1.1.0` (?) Actually daemon version `1.7.0` in code. And extension `1.7.0` → `1.8.0`.
- `protocol_version` `1.7 -> 1.8`.
- `wxt.config.ts` manifest version.
- `Config` model default.
- Docs.

---

## 5. Implementation Roadmap (Phased, non-breaking)

### Phase DS-0 — Scaffolding (no behavior change)
- Create `providers/` module in daemon with base+registry+qwen provider copying current behavior.
- Create `lib/providers/` and `lib/dom-adapter/base.ts` in extension, extract Qwen adapter into subclass.
- All tests pass, provider still hard-coded to qwen.
- Bump version files prepared.

### Phase DS-1 — Extension Multi-Brain
- Implement `DeepSeekDomAdapter` with best-guess selectors + text heuristics.
- Update `wxt.config.ts` host_permissions and content script matches.
- Update `content.ts` detector + factory, show provider badge.
- Update `background.ts` to handle multiple origins, provider mismatch validation.
- Manual test: open mock-deepseek.html, verify textarea detection, injection, response reading.

### Phase DS-2 — Daemon Multi-Brain
- Add `BrainProviderConfig` to `config.py`, migrate default.
- Update `prompt_builder.py` to accept provider, inject provider-specific instructions.
- Update `parser.py` to strip `<think>` tags, handle deepseek thinking wrappers.
- Update `session_health.py` to provider-aware.
- Update `server.py` WS to carry provider.
- Migration for DB `provider` column.

### Phase DS-3 — E2E Wiring
- Remove hard-coded systemPrompt in `content.ts`; instead implement daemon-driven inject: daemon builds prompt via `prompt_builder`, firewall pipeline, then sends via WS `inject_prompt` to extension, extension injects + auto-send.
- Ensure manual relay path still uses same parser.
- Sidebar UI adds provider selector, status indicator.
- Auto-send controller already generic but test with deepseek rate-limit phrases.

### Phase DS-4 — Docs, Mocks, Quality Gates
- Update `README.md`, `ARCHITECTURE.md`, `SPEC.md` (brain provider list, state machine unchanged, spec: Primary Brain now list), `SECURITY.md`, `TROUBLESHOOTING.md`.
- Add `docs/BRAIN_PROVIDERS.md`.
- Add mock-deepseek page, e2e tests, unit tests.
- Run lint, typecheck, pytest per quality gate checklist (10 items in SPEC).
- Verify backward compat: old `.qpp.yaml` without brain still works → qwen.

---

## 6. Risks & Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| DeepSeek DOM changes frequently | Adapter breaks, injection fails | Use heuristic scanning (multiple selector strategies + visible last textarea fallback) already; keep fallbackSelectors list; fail-closed to NEEDS_HUMAN + manual relay; add doctor command to check DOM health. |
| DeepSeek <think> handling fails JSON extraction | ParseError strikes → NEEDS_HUMAN | Add `clean_thinking_tags` before extraction; ensure balanced JSON extraction scans after stripping but also tries original text; add extensive unit tests. |
| Multi-tab provider conflict | Run bound to Qwen but user opens DeepSeek | Validation in background.ts rejects second provider claiming same run_id unless user explicitly rebinds + approval popup in sidebar; state machine adds PROVIDER_MISMATCH error code. |
| ToS violation perception | Account suspension risk | Add explicit ToS verification warning for both providers in README, SECURITY, and as required explicit confirmation before enabling auto-send per provider; keep manual mode default. |
| Extension permission increase | Security review concern | Host permissions still limited explicit list, not `<all_urls>`; PHASE_0_5_REPORT checklist updated. |
| Protocol version mismatch old clients | Manual relay packets without provider field | Keep parser tolerant: provider field optional, defaults to qwen; server accepts missing provider. |
| Prompt size budget | DeepSeek context smaller? | Firewall char budget enforcement unchanged; attachment handling via artifacts still works. |
| DeepSeek rate limit stricter | Auto-send triggers ban | Increase default min/max delay for deepseek auto_send_defaults, add server busy phrase detection, stop auto-send quicker. |
| Branding confusion | Repo name Qwen-PP | Document as QPP multi-brain; keep internal name, clarify in README that it supports Qwen & DeepSeek. |
| Testing without live account | Cannot verify selectors | Create mock-deepseek.html + Playwright E2E against mock; add live manual verification checklist similar to Qwen phase report. |

---

## 7. File Touch List (anticipated)

**Daemon:**
- `daemon/qpp_daemon/config.py` → add BrainProviderConfig, protocol 1.8
- `daemon/qpp_daemon/web_brain/providers/{base,qwen,deepseek,registry,__init__}.py` → new
- `daemon/qpp_daemon/web_brain/prompt_builder.py` → provider arg, use registry
- `daemon/qpp_daemon/web_brain/parser.py` → think tag cleaning, provider param
- `daemon/qpp_daemon/web_brain/session_health.py` → provider param
- `daemon/qpp_daemon/server.py` → carry provider in create_run, inject_prompt, health
- `daemon/qpp_daemon/db/models.py` + migration → provider column
- `daemon/tests/test_providers.py` → new
- `daemon/tests/test_parser_deepseek.py` → new
- `daemon/qpp_daemon/cli.py` → maybe print provider list in doctor

**Extension:**
- `apps/extension/wxt.config.ts` → hosts + matches
- `apps/extension/lib/dom-adapter/` → split base/qwen/deepseek/index
- `apps/extension/lib/dom-adapter.ts` → deprecated / wrapper to new
- `apps/extension/lib/providers/{types,qwen,deepseek,registry,detector}.ts` → new
- `apps/extension/entrypoints/content.ts` → detector, factory, remove hardcoded prompt, badge, health phrases
- `apps/extension/entrypoints/background.ts` → multi-origin tab query, provider mismatch, inject_prompt forwarding
- `apps/extension/entrypoints/sidebar.tsx` → provider badge + selector
- `apps/extension/lib/ws.ts` → maybe provider in heartbeat
- `apps/extension/tests/` → adapter unit tests

**Docs/Config:**
- `README.md` → multi-brain
- `docs/ARCHITECTURE.md` → provider abstraction
- `docs/SPEC.md` → Primary Brain section lists supported, update config section
- `docs/SECURITY.md` → DeepSeek ToS
- `docs/BRAIN_PROVIDERS.md` → new file documenting selectors & quirks
- `docs/TROUBLESHOOTING.md` → deepseek troubleshooting
- `.qpp.yaml` example → add brain section
- `configs/default.yaml` → if exists, add brain defaults

**Tests/E2E:**
- `tests/e2e/qwen-pp-e2e.spec.ts` → generalize or add deepseek variant
- `tests/e2e/mock-deepseek.html` → new

---

## 8. Example Interface Drafts

### 8.1 Extension Provider Detection

```ts
// detector.ts
export type ProviderId = 'qwen'|'deepseek';
export function detectProvider(url: string): ProviderId {
  const u = url.toLowerCase();
  if (u.includes('deepseek.com')) return 'deepseek';
  return 'qwen';
}
```

### 8.2 Prompt Builder New Preamble (v1.8)

```
[QPP Protocol v1.8]
Run ID: abc-123
Nonce: s3cr3t
Provider: deepseek
Task: ...
---
[Provider Note for deepseek]
Your reasoning may be inside <think> tags. After finishing reasoning, output ONE JSON object alone.
CRITICAL: Final output must be valid JSON with keys tool, parameters, nonce.
...
```

### 8.3 Parser Cleaning Order (v1.8)

```
raw -> clean_unicode_whitespace -> strip_ab_comparison -> clean_thinking_tags -> clean_line_numbers -> extract_balanced_json_objects -> strict/fenced/repair
```

Where `clean_thinking_tags`:
```python
RE_THINK = re.compile(r"<think>.*?</think>", re.DOTALL|re.IGNORECASE)
RE_THOUGHT = re.compile(r"<thought>.*?</thought>", re.DOTALL|re.IGNORECASE)
def clean_thinking_tags(text):
    text = RE_THINK.sub("", text)
    text = RE_THOUGHT.sub("", text)
    return text
```

---

## 9. Open Questions for Implementation Decisions

1. **Naming**: Keep `qwen-pp` repo name vs rename to `brain-pp` or `qpp`? Recommendation: Keep repo but docs say QPP supports multiple brains; pyproject `name` could remain `qpp-daemon`; extension name could become `QPP Relay — Qwen + DeepSeek`.
2. **Auto-detect vs explicit selection**: Default `auto_detect: true` means provider derived from open tab URL; if user opens both Qwen & DeepSeek tabs, first bound wins. Should we ask user to pick at Start Run? Proposal: Sidebar shows detected provider + dropdown to override before Start Run; stored in chrome.storage.local.
3. **DeepSeek model choice (V3 vs R1)**: User toggles DeepThink in UI manually; extension could read toggle state and include in prompt context. Phase 1 manual; Phase 2 detect.
4. **Provider-specific system prompts**: Should skill templates have provider variants (`skillname.qwen.yaml` vs `skillname.deepseek.yaml`)? Starting simple: single template with interpolated `{provider}` variable.
5. **Multi-provider simultaneous runs**? Spec says one active run at a time; should we keep that? Yes for v1.8.
6. **Protocol version bump strategy**: Backward compat for old extension v1.7 still working with daemon v1.8? Yes by making provider optional, default qwen.

---

## 10. Acceptance Criteria for Done (Design Verified)

- [ ] Registry exists daemon + extension, adding new brain is < 3 files.
- [ ] Qwen flow unchanged when provider=qwen.
- [ ] DeepSeek mock page: textarea detection, inject, response read, observer works.
- [ ] Parser passes Qwen examples AND DeepSeek thinking examples.
- [ ] Prompt builder outputs provider field and per-provider instructions.
- [ ] Extension manifest allows both hosts, not <all_urls>.
- [ ] Background correctly forwards messages for both origins, rejects cross-provider rebinding without explicit consent.
- [ ] Sidebar shows provider badge and manual relay still works same parser path.
- [ ] Docs updated for DeepSeek ToS verification warnings (same as Qwen warning).
- [ ] No daemon direct API calls to DeepSeek (same invariant).
- [ ] Tests: unit for provider registry, parser with think tags, e2e mock for deepseek.

---

## 11. TL;DR Architectural Summary

> Introduce **BrainProvider abstraction**. Daemon registry defines origin, selectors metadata, prompt quirks, ToS, health phrases. Extension splits `QwenDomAdapter` into `BaseDomAdapter` + provider-specific adapters, with URL detector + factory. Manifest adds `chat.deepseek.com`. Background becomes multi-origin aware with provider mismatch guard. Prompt builder adds `Provider:` field and provider-specific JSON-only instruction that accounts for `<think>` tags. Parser adds `clean_thinking_tags` step before balanced JSON extraction. Config adds `brain.default` and `supported` list, protocol bumps to 1.8, DB runs get provider column. Security docs add DeepSeek ToS warning. All current invariants (dumb relay, firewall, nonce, policy, sandbox, manual relay same path) preserved. Future brain added by one provider file each side.

---

## 12. Next Step (When Implementing)

Begin with Phase DS-0 scaffolding — no behavior change — then DS-1 extension DOM adapters validated against mock-deepseek.html live, then DS-2 daemon side. Ensure tests pass at each phase per Quality Gate (code, tests, lint, typecheck, docs, acceptance, manual steps, limitations, no critical TODO).

*Design prepared for engineering — no code changes in this commit.*
