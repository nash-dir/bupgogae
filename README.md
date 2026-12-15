# ⚖️ 법고개 (Bupgogae) - AI 답변 사건번호 확인 도구

[![Chrome Web Store](https://img.shields.io/chrome-web-store/v/ippnejkimhofmcbghlkabbhhgiehgajf)](https://chromewebstore.google.com/detail/법고개-bupgogae/ippnejkimhofmcbghlkabbhhgiehgajf)
[![CI](https://img.shields.io/github/actions/workflow/status/nash-dir/bupgogae/ci.yml?branch=main&label=CI)](https://github.com/nash-dir/bupgogae/actions/workflows/ci.yml)
[![License: GPLv3](https://img.shields.io/badge/license-GPLv3-blue.svg)](LICENSE.txt)

![demo](docs/demo.gif)

**법고개(Bupgogae)**는 대형 언어 모델(LLM)의 법률 답변에 표시된 한국 사건번호를 찾아 현재 브라우저의 공개 판례 DB와 대조하는 크롬 확장프로그램입니다.

법률 답변의 판례 인용은 원문과 추가 자료로 직접 확인해야 합니다. 법고개는 사건번호 확인을 빠르게 시작할 수 있도록 보조하며, 판례의 진위나 AI 답변 전체의 정확성을 보장하지 않습니다.

확인 범위는 **법원·헌법재판소 판례**입니다. 조세심판원·특허심판원 자료는 포함하지 않으며, 법원의 조세 사건과 특허법원 판결은 포함합니다.

## ✨ 주요 기능

* **🚦 4상태 사건번호 표시**
  * 🟢 **DB에서 찾음**: 현재 활성 공개 DB에서 해당 사건번호를 찾음 (공개 일련번호 기반 원문 링크)
  * 🟠 **DB에서 찾지 못함**: 현재 로컬 DB에 해당 사건번호가 없음 (새 판례·비공개·DB 갱신 지연 가능)
  * 🔴 **형식·지원 범위 경고**: 미래 연도, 0번, 현재 제품의 조회 연도 하한(법원 1945년·헌법재판소 1988년) 검사 실패. 법적 부존재 판정이 아님
  * ⚪ **검증 미완료**: 시간 초과나 시스템 오류로 로컬 DB 조회를 완료하지 못함. DB 미확인과 구분
* **🌐 멀티 LLM 플랫폼 지원 (어댑터 패턴 적용)**
  * ChatGPT (`chatgpt.com`)
  * Claude (`claude.ai`)
  * Google Gemini (`gemini.google.com`)
  * Microsoft Copilot (`copilot.microsoft.com`, `copilot.com`, `copilot.cloud.microsoft`) — 실험적 지원
  * Perplexity (`perplexity.ai`, `www.perplexity.ai`)
  * Grok (`grok.com`) — 실험적 지원
* **📖 사이드바 판례 원문 뷰어**
  * 초록색(DB에서 찾음) 배지의 원문 링크를 누르면 `www.law.go.kr` 원문을 우측 뷰어에서 조회합니다. 배지는 Tab·Enter·Space로 조작하고, Escape로 안내창·뷰어를 닫을 수 있습니다.
* **⚙️ 적용 범위 설정**
  * 전체·사이트별 적용 여부, 법원·헌법재판소 확인 범위, 미확인 사건번호 안내 배너를 설정할 수 있습니다. 법원·헌재 필터는 새로고침 없이 현재 대화에 반영됩니다.
* **📋 미확인 판례 일괄 복사**
  * 주황색(DB 미확인) 사건번호가 감지되면 안내 배너의 **'사건번호 복사' 버튼**으로 클립보드에 일괄 복사합니다. 단축키(`Alt+C`)도 지원하지만, 일부 서비스가 단축키를 가로채는 경우 버튼이 안정적으로 동작합니다. 팝업에서 안내 배너 표시 여부를 켜고 끌 수 있습니다.
* **📦 번들 DOM 어댑터**
  * 6개 플랫폼과 법령정보센터의 DOM 셀렉터는 확장프로그램에 포함된 `data/adapters.json`만 사용합니다. 셀렉터 변경은 웹스토어 업데이트로 배포합니다.
* **⚡ 초고속 로컬 매칭**
  * 수십만 건의 판례 메타데이터를 압축된 JSON 형태로 로컬 IndexedDB에 동기화하여, 외부 API 통신 지연 없이 즉각적으로 조회합니다.
* **🔒 로컬 텍스트 판별**
  * 답변 텍스트의 패턴 탐색과 DB 대조는 브라우저에서 수행하며, 프롬프트·답변 텍스트를 외부 분석 서버로 전송하지 않습니다. DB·manifest 갱신과 사용자가 요청한 원문 조회에는 보조 네트워크 통신이 있습니다. 자세한 내용은 [개인정보처리방침](PRIVACY.md)을 참고하세요.

## 0.10.0 변경사항

* 6개 챗봇의 배지 표시와 원문 뷰어 사용성을 개선했습니다.
* 원문을 빠르게 전환할 때 이전 응답이 최신 판례를 덮던 문제를 수정했습니다.
* 법원·헌재 필터를 현재 대화에 즉시 반영하고, 업데이트 후에도 전체 OFF 설정을 유지합니다.
* 키보드와 포커스 복귀, 좁은 화면의 툴팁, 팝업의 대비·스크롤을 보완했습니다.
* 화면 선택자는 확장에 포함해 배포하며, 이전 원격 선택자 캐시를 제거합니다.

스토어 제출용 상세 설명과 changelog는 [0.10.0 게시 문구](store/release-0.10.0.ko.txt)를 참고하세요.
확장 버전과 DB 통신 계약은 별개이며, 0.10.0도 기존 `v0.9.0` DB 계약을 사용합니다.

## 🚀 설치 방법

**방법 1: Chrome 웹 스토어 설치 (권장)**
* [Chrome 웹 스토어에서 법고개 다운로드](https://chromewebstore.google.com/detail/법고개-bupgogae/ippnejkimhofmcbghlkabbhhgiehgajf) 페이지에 접속하여 스토어 버전으로 설치합니다.

**방법 2: 개발자 모드 설치 (수동 최신 빌드)**
1. 이 저장소를 로컬로 Clone 하거나 ZIP 파일로 다운로드합니다.
2. 크롬 브라우저에서 `chrome://extensions/` 에 접속합니다.
3. 우측 상단의 **'개발자 모드'**를 활성화합니다.
4. **'압축해제된 확장 프로그램을 로드합니다'** 버튼을 클릭하고, 다운로드한 폴더 내의 `extension/` 디렉토리를 선택합니다.

## 👨‍💻 개발자

**nash (개발하는 IP 변호사)**

기술과 법률의 경계에서 새로운 가치를 만들어갑니다.

## 📝 라이선스 및 고지

이 프로젝트는 [GNU GPLv3](LICENSE.txt) 라이선스를 따릅니다.

판례·헌재결정례 메타데이터의 제공 출처는 **법제처 국가법령정보센터의
[국가법령정보 공동활용 Open API](https://open.law.go.kr/)**이며, 재판·결정의
작성 기관은 각 법원과 헌법재판소입니다. 법고개는 이들 기관이 운영하거나
판례의 진위·법적 효력을 보증하는 서비스가 아닙니다.

법고개가 수행한 사건번호 정규화·검증된 오류 정정은 원천 자료 자체의 공식
수정과 구분합니다. 원문·원본 필드와 정정 근거를 보존하며, 최종 내용은
공공 출처의 원문을 확인해야 합니다. GPLv3 고지는 소프트웨어에 적용되며,
제3자 자료의 권리까지 법고개가 새로 허락한다는 의미는 아닙니다.

```
bupgogae
Copyright 2026 nash-dir

이 소프트웨어의 코드 일부는 LLM 기반 AI 도구(Google Gemini, Anthropic Claude)의
보조를 받아 생성되었습니다. 최종 구현은 저자가 직접 검토, 테스트 및 승인하였습니다.
```

---

# ⚖️ Bupgogae — AI Response Case-Number Checker

**Bupgogae (법고개)** is a Chrome extension that finds Korean case numbers displayed in LLM answers and compares them with the public case-law database currently active in the browser.

Case citations in AI answers still require direct review of the source. Bupgogae helps start that review; it does not guarantee authenticity, legal validity, or the accuracy of the surrounding answer.

Coverage is limited to courts and the Constitutional Court. Court judgments on taxation and patent disputes remain included; administrative tribunal decisions are excluded.

## ✨ Key Features

* **🚦 4-State Case-Number Status**
  * 🟢 **Found in DB**: the case number was found in the currently active public database (original-source link via public serial ID)
  * 🟠 **Not found in DB**: the current local database has no matching case number; this can also reflect a new, unavailable, or not-yet-synchronized record
  * 🔴 **Format/support-range warning**: the candidate fails a structural or current product-range check (future year, zero serial, or the lookup year floor); this is not a legal nonexistence finding
  * ⚪ **Verification incomplete**: a timeout or system error prevented the local lookup from completing; this is not a DB miss
* **🌐 Multi-LLM Platform Support (Site Adapter Pattern)**
  * ChatGPT (`chatgpt.com`)
  * Claude (`claude.ai`)
  * Google Gemini (`gemini.google.com`)
  * Microsoft Copilot (`copilot.microsoft.com`, `copilot.com`, `copilot.cloud.microsoft`) — experimental
  * Perplexity (`perplexity.ai`, `www.perplexity.ai`)
  * Grok (`grok.com`) — experimental
* **📖 Built-in Sidebar Viewer**
  * Open the source link in a Green (Found in DB) badge to load the selected document from `www.law.go.kr` in the sidebar. Use Tab, Enter and Space for badges; Escape closes the information panel or viewer.
* **⚙️ Scope Settings**
  * Enable or disable all sites or an individual site, court and Constitutional Court checks, and the missing-case notification banner. Category filters rescan the current conversation without reloading it.
* **📋 Extract Cases Not Found in the Local DB**
  * When Orange (Not found in local DB) case numbers are detected, copy them all to your clipboard via the **"Copy case numbers" button** on the notification banner. The `Alt+C` shortcut also works, but the button stays reliable when a site overrides the shortcut. The banner can be toggled on/off from the popup.
* **📦 Bundled DOM Adapters**
  * Selectors for the six chat platforms and law.go.kr come only from packaged `data/adapters.json`. Selector corrections ship through Web Store updates.
* **⚡ Local Matching**
  * Case metadata is compressed and synchronized to local IndexedDB, avoiding a per-citation external analysis request.
* **🔒 Local Text Analysis**
  * Displayed-response pattern matching and database lookup happen in the browser, and that text is not transmitted externally. Supporting network calls update the database/manifest and fetch an original document when requested by the user; see the [Privacy Policy](PRIVACY.md).

## What's New in 0.10.0

* Improved badge compatibility across six chat platforms and original-document navigation.
* Prevented older source responses from replacing the latest selected decision.
* Applied category filters to the current conversation and preserved global OFF across updates.
* Improved keyboard focus, narrow-screen tooltips, popup contrast and scrolling.
* Bundled all selectors with the extension and removed legacy remote selector caches.

Extension releases and DB contracts are versioned independently: 0.10.0 continues to use the `v0.9.0` DB contract.

## 🚀 Installation

**Method 1: Chrome Web Store (Recommended)**
* Install directly from the [Chrome Web Store](https://chromewebstore.google.com/detail/법고개-bupgogae/ippnejkimhofmcbghlkabbhhgiehgajf).

**Method 2: Developer Mode (Manual latest build)**
1. Clone or download this repository.
2. Navigate to `chrome://extensions/` in Chrome.
3. Enable **Developer Mode** in the top right corner.
4. Click **"Load unpacked"** and select the `extension/` directory.

## 📝 License & Notice

This project is licensed under [GNU GPLv3](LICENSE.txt).

```
bupgogae
Copyright 2026 nash-dir

This product includes code that was partially generated with the assistance
of LLM-based AI tools (Google Gemini, Anthropic Claude).
The final implementation was reviewed, tested, and approved by the author.
```

---

# 🏗️ Architecture

> **Defensive Publication Notice (방어적 공개 고지)**
>
> This document is a deliberate public disclosure of the technical concepts embodied in this project, first published under GPLv3 on March 22, 2026. The authors intend for this disclosure to constitute **prior art** under patent law (35 U.S.C. §102; 대한민국 특허법 제29조), thereby preventing any party — including the authors — from obtaining patent protection over the methods described herein.

---

## Core Concept 1: Site Adapter Pattern for Case-Number Matching

### Problem

Each LLM chatbot platform (ChatGPT, Claude, Gemini, Copilot, Perplexity, Grok, etc.) renders AI-generated responses in a unique DOM structure. A browser extension that locates case-number citations and compares them with a local public database must navigate these heterogeneous DOMs without coupling its core detection logic to any single platform.

### Solution

The extension implements a **Site Adapter Pattern** — a variant of the Strategy pattern — that decouples site-specific DOM traversal from the shared detection pipeline. The architecture consists of:

1. **Abstract Base Class (`SiteAdapter`)**: Defines the interface contract:
   - `siteId` — unique site identifier string
   - `displayName` — human-readable platform name
   - `resolveResponseSelectors()` — returns the ordered CSS response selectors loaded from the bundle
   - `findResponseContainers()` — executes the selector resolution algorithm (inherited from base class)

2. **Concrete Adapters**: Each platform has a dedicated adapter (e.g., `GeminiAdapter`, `ChatGPTAdapter`) that defines its site ID and display name. Platform selectors are loaded from packaged `data/adapters.json`; detection logic is shared by the base adapter.

3. **Hostname-Based Registry**: A static `ADAPTER_MAP` maps hostnames to adapter class names. On page load, `getAdapter()` performs an exact hostname match against the registry and instantiates the corresponding adapter.

4. **Shared Core Pipeline**: Operates identically regardless of which adapter is active:

```
MutationObserver → settle (process after the response stops mutating)
    → adapter.findResponseContainers()     [adapter-specific]
    → processContainer(container)           [TreeWalker, cooperative scan, filters editables]
    → extractCaseNumbers(text)              [shared, whitelist regex]
    → validateCaseNumber(parsed)            [shared, Red filter cascade]
    → compressCaseKey(parsed)               [shared, Hangul→ASCII]
    → chrome.runtime.sendMessage(LOOKUP_BATCH)  [shared, IPC to SW]
    → renderPrecedentBadges(textNode)       [shared, one-pass: Green/Orange/Red/Gray]
```

> **Render timing (settle + single-pass).** Some platforms (e.g., Gemini, Copilot, Grok) re-render the response subtree while streaming, discarding externally injected badge nodes. To avoid flicker, the pipeline waits for the subtree to go quiet (a **settle** window) before processing, then renders once. Within a text node, all matches are split and badged in a **single pass** (`renderPrecedentBadges`), so case numbers listed across consecutive lines — which some platforms place in one text node — all appear together instead of one-per-cycle.

### Selector Resolution Algorithm

The base class `findResponseContainers()` tries bundled selectors in order, skipping duplicates. It excludes explicit user messages, editable roots, and whole-page roots such as `main`. The first selector with usable response containers determines the set for that scan cycle.

### Bundled Selector Configuration

The adapter pattern is retained, but `extension/data/adapters.json` is the sole source of response selectors and law.go.kr original-document selectors. The registry loads this packaged file using `chrome.runtime.getURL()`; the sidebar shares that loader. No remote selector requests, storage overrides, or automatic selector refresh messages are used. Missing configuration does not trigger a whole-page scan or a remote fallback.

DOM corrections require compatibility tests and a Web Store update. Installation/update and browser startup remove the legacy `bupgogae_remote_adapters` and `bupgogae_adapter_sync_state` keys. Public case-law DB synchronization, its ETag/integrity checks, and sync alarms continue independently.

**Legacy compatibility:** Keep the existing R2 `adapters.json` object and its public URL available for older installed extensions during the transition. This client change does not delete or disable that server resource. Do not remove it as part of packaging or deployment; retire it separately after deciding that support for those older versions can end.

### Input Exclusion Filter

The `createTextWalker()` filter used by `processContainer()` rejects text nodes inside editable areas, user messages, and extension badges. Editable exclusions include:
- `parent.isContentEditable === true`
- `parent.closest('[contenteditable="true"], [contenteditable=""], textarea, [role="textbox"]')` returns non-null

The adapter selects response containers first. Explicit user message markers are excluded even when a broad site selector matches them. Selector compatibility still requires live review when a service changes its DOM.

```
┌─────────────────────────────────────────────────────────────┐
│                   Core Pipeline (shared)                    │
│                                                             │
│  MutationObserver → extractCaseNumbers → validate → lookup  │
│                          → renderBadge                      │
│                              ↑                              │
│                   findResponseContainers()                  │
│                    (delegated to adapter)                   │
└──────────────────────────┬──────────────────────────────────┘
                           │
       ┌─────────┬─────────┼─────────┬─────────┐
       │         │         │         │         │
  ┌────┴───┐ ┌──┴────┐ ┌──┴────┐ ┌──┴─────┐ ┌─┴──────┐
  │ Gemini │ │ChatGPT│ │Claude │ │Copilot │ │Perplex.│ ...
  │Adapter │ │Adapter│ │Adapter│ │Adapter │ │Adapter │
  └────────┘ └───────┘ └───────┘ └────────┘ └────────┘
```

---

## Core Concept 2: Multi-Tier Pre-Database Filtering (Red Filter Cascade)

### Problem

Naively querying a database for every potential case number extracted from LLM text incurs unnecessary latency and produces ambiguous results. Some candidate strings fail the structural rules of Korean case-number formatting and can be rejected without a database lookup; that format result alone does not determine whether the surrounding answer is truthful.

### Solution

The extension implements a **Multi-Tier Pre-Database Filtering** system — a 3-level format-check cascade applied before any database query. Red / Orange / Green / Gray report only format-check failure, current-local-DB miss, current-local-DB hit, or lookup-not-completed; they are not confidence scores.

### 4-State Output Taxonomy

| Class | Meaning | Determined By |
|-------|---------|---------------|
| 🔴 **Red** (Format/support-range warning) | Candidate failed a structural or current product-range check; this does not prove legal nonexistence | Pre-DB cascade (zero latency) |
| 🟠 **Orange** (Not found in local DB) | Format checks passed; no match in the currently active local DB | DB lookup: no match |
| 🟢 **Green** (Found in local DB) | Match in the currently active public DB snapshot | DB lookup: match found |
| ⚪ **Gray** (Verification incomplete) | Lookup did not complete; this is not a DB miss | Timeout or system error after retries |

### 3-Level Validation Cascade

Before any IndexedDB query, each candidate passes through this cascade **in strict order**. The first failing check immediately classifies the candidate as Red and halts further processing:

| Level | Check | Rule | Example | Rationale |
|-------|-------|------|---------|-----------|
| 🔴 L1 | **Future year** | `fullYear > currentYear` | `2030다12345` | No case can exist in the future |
| 🔴 L2 | **Below product range** | `< 1945` (court), `< 1988` (헌재) | `1940다100`, `1987헌마1` | Current lookup-policy floor; not a legal nonexistence finding |
| 🔴 L3 | **Zero serial** | `parseInt(serial) === 0` | `2020다0` | Serial numbers are 1-indexed |

**Why there is no "invalid code" check in this cascade**: case-code validity is enforced *upstream*, at the extraction stage, not here. The whitelist extraction regex (see Core Concept below) only emits candidates whose code is in `case_code_map` (~159 registered types). An unregistered code — a hallucinated `뿡`, or another agency's code such as `부해` (labor commission) / `형제` (prosecution) — is therefore never extracted and receives **no badge at all**. That silence *is* the signal: the extension highlights only the citations it can actually reason about, rather than flagging every unknown token Red. Because all reachable candidates already carry a registered code, this cascade only needs to check the year and serial.

**Key insight**: Red badges with strikethrough appear before a database query, while Green/Orange classifications require an asynchronous `LOOKUP_BATCH` IPC round-trip. Gray is reserved for a lookup that still failed after retries.

### 2-Digit Year Normalization

Legacy Korean case numbers use 2-digit years (e.g., `99다카34567`). The system expands these relative to the **current year** with a sliding window (`expandTwoDigitYear`): a 2-digit year resolves to the most recent past year not exceeding the current year. For example, in 2026: `26` → 2026, `27` → 1927, `99` → 1999, `00` → 2000. This avoids a hardcoded pivot that drifts over time — a fixed `30` pivot would wrongly read `30다1` as 1930 from 2030 onward.

## Anatomy of a Korean Case Number

Korean case numbers follow a strict `[Year][Code][Serial]` structure:

```
         2015    다      6302
         ────   ──      ────
         Year   Code    Serial
         4-digit  Hangul  1-7 digit
                1-4 char
```

| Component | Rules | Examples |
|-----------|-------|----------|
| **Year** | 4 digits (`19xx`/`20xx`), or legacy 2-digit | `2015`, `99` |
| **Case Code** (사건부호) | 1–4 Hangul characters from ~159 valid types | `다`, `가합`, `다카`, `준재가단` |
| **Serial** | 1–7 digit sequential number | `6302`, `215133` |

Challenges making regex design non-trivial:

* **No delimiters** — `2015다6302` has no spaces or punctuation separating components
* **Variable-length codes** — codes range from 1 to 4 Hangul characters (`다` vs `준재가단`)
* **Legacy 2-digit years** — `99다카34567` must be disambiguated
* **Non-court codes** — other government agencies (노동위원회, 검찰청, 중재원 etc.) use different case codes that must not be confused with court codes. A whitelist regex (built from `case_code_map`) solves this at the extraction stage.

### Regex Detection: Whitelist Strategy

Instead of a broad regex that captures all Hangul combinations and filters afterward, the extension builds a **dynamic whitelist regex** from the `case_code_map` at initialization:

```
Static (fallback):   /[가-힣]{1,4}/        ← matches ANY Hangul (high false positives)

Dynamic (primary):   /(가합|가단|다|나|마|카|...)/ ← matches ONLY registered codes
                     Built from case_code_map keys, sorted longest-first
```

At `initMeta()`, the extension sorts all ~159 case codes by length (descending) to ensure greedy matching (`가합` before `가`), then builds a single `RegExp`:

```javascript
// Built dynamically from case_code_map keys.
// (?<![0-9]) — left boundary so a run of digits (phone/account numbers)
//              isn't mis-split into a bogus 2-digit-year case number.
_courtCaseRegex = new RegExp(
  `(?<![0-9])((?:19|20)\\d{2}|\\d{2})(${sortedCodesPattern})(\\d{1,7})(?![0-9])`, 'g'
);
```

This **whitelist approach** eliminates false positives from non-court case codes (e.g., `부해` from labor commissions, `형제` from prosecutors) at the extraction stage, rather than requiring a downstream Red filter. The same dynamic regex also covers Constitutional Court codes (`헌가`, `헌마`, …) since they live in `case_code_map`. The leading `(?<![0-9])` and trailing `(?![0-9])` boundaries prevent surrounding digit runs from being truncated into a different case number.

An additional snapshot-derived allowlist applies only to identifiers that are exactly four
characters long (`YY` + one-Hangul case code + one-digit serial). Such a candidate is accepted
only when its compressed key exists in the active DB snapshot. Isolated four-character text
nodes are checked against an in-memory `Set` before regex execution; identifiers of five or
more characters, including `89헌마1` and four-digit-year citations such as `2026헌가1`, keep
the normal code-whitelist path.

---

## Core Concept 3: Local Text-Matching Architecture

### Problem

Analyzing user conversations with AI chatbots is inherently privacy-sensitive. A server-based verification system would require transmitting conversation text — including prompts and responses — to an external API, creating privacy risks, network dependency, and latency.

### Solution

Prompt/response pattern matching and case-number database lookup occur inside the user's browser. The public database is stored in IndexedDB, and prompt/response text is not sent to the update server. This local matching path is separate from supporting requests for database/manifest updates and user-requested original documents.

### Data Flow: Local Text Matching

```
User's Browser (prompt/response text stays in this local path)
┌──────────────────────────────────────────────────────────────────┐
│                                                                  │
│  LLM Response Text                                               │
│       │                                                          │
│       ▼                                                          │
│  [Whitelist Regex] case_code_map 기반 동적 정규식 (법원 + 헌재)     │
│       │ { year, code, serial, type }                              │
│       ▼                                                          │
│  [Red Filter Cascade] L1→L2→L3                                   │
│       │ pass? ──── fail → 🔴 Red badge (instant, zero latency)  │
│       ▼                                                          │
│  [Key Compression] "2015다6302" → "15Da6302"                     │
│       │ ASCII key                                                │
│       ▼                                                          │
│  [LOOKUP_BATCH IPC] Content Script → Service Worker              │
│       │                                                          │
│       ▼                                                          │
│  [IndexedDB Query] Single readonly transaction                   │
│       │ found? ── yes → 🟢 Green badge (+ law.go.kr link)      │
│       │            no → 🟠 Orange badge (manual check prompt)   │
│       │         error → ⚪ Gray badge (verification incomplete) │
│       ▼                                                          │
│  [Badge Render] Inline highlight + tooltip with metadata         │
│                                                                  │
└──────────────────────────────────────────────────────────────────┘
Supporting network path (no prompt/response text attached):
  api.bup.live  ← db.json.gz / manifest.json
  www.law.go.kr ← selected original document, only after a user request
```

### Key Compression & Romanization

Case numbers are compressed from variable-length Hangul into compact fixed-structure ASCII keys for fast IndexedDB lookups:

```
Original:    2015다6302     →  Compressed:  15Da6302
             ┌────┐               ┌──┐
             Year suffix (2 digits)
                  ┌─┐                  ┌──┐
                  Romanized code (case_code_map)
                      ┌────┐                ┌────┐
                      Serial (as-is)
```

The `case_code_map` maps ~159 Hangul case codes to short romanized abbreviations (~40% reduction in average key length).

### Positional Array Encoding

Each entry uses positional arrays instead of named fields to minimize JSON overhead:

```json
{
  "15Da6302":  [[612529, 1, 230101, "양도소득세부과처분취소"]],
  "24Du56290": [[612529, 1, 251204, "부당이득금"]]
}
```

| Index | Field | Encoding |
|-------|-------|----------|
| `[0]` | Serial ID | Numeric → direct `law.go.kr` link |
| `[1]` | Court code | Integer → `court_code_map` reverse lookup |
| `[2]` | Decision date | `YYMMDD` compact (6 digits) |
| `[3]` | Case name | Raw string (plain text) |

### Case Name Storage — Why Plain Text?

Case names are stored as raw strings without tokenization. We evaluated two compression strategies and rejected both:

| Tokens | Strategy | Raw Saved | After gzip | Decode Collisions |
|-------:|----------|----------:|-----------:|------------------:|
| 34 | Flat | 8.6% | ~0.2 MB | 0 |
| 400 | BPE | 48.0% | ~0.5 MB | 0 |

**Decision**: Store raw text. gzip (applied by `.crx` packaging and R2 transfer) already compresses JSON efficiently. The marginal ~0.2–0.5 MB savings do not justify the added encoding complexity, debugging difficulty, or decode overhead.

### Manifest-First Static File Sync

The automatic update path downloads the public database and integrity manifest. Selectors are packaged with the extension. Requests do not attach prompt/response text, telemetry, or analytics payloads:

```
   Serverless Pipeline (daily 22:00 KST)   Extension
   ┌──────────────────────────┐            ┌──────────────────────────┐
   │ 법제처 API → master.db   │            │ Install: load bundled DB │
   │ (date-modulus scan)      │            │ from extension/data/     │
   │          ↓               │            │          ↓               │
   │ master.db → db.json.gz   │            │ Every 6h: fetch manifest │
   │          ↓               │            │ then hash-addressed DB   │
   │ object → manifest →      │──────────→ │ Hash match? stage : keep │
   │ legacy fixed-key mirror  │            │ last-known-good snapshot │
   │          ↓               │            │          ↓               │
   │ Telegram report          │            │ Inactive-store staging   │
   │                          │            │ + active pointer switch  │
   └──────────────────────────┘            └──────────────────────────┘
```

* **Snapshot deploy** — one gzip JSON object (~3 MB) contains the complete currently published snapshot; this does not claim that the public source itself is exhaustive
* **Atomic publication** — a content-addressed `objects/<sha256>.json.gz` is uploaded first, `manifest.json` commits that object second, and the legacy `db.json.gz` mirror is updated last. A failed manifest upload leaves old clients untouched; a failed mirror upload leaves new clients on the committed immutable object and old clients on their previous fixed-key snapshot.
* **Hash-first caching** — an unchanged manifest hash skips the DB download; a downloaded DB must match the manifest SHA-256 before staging
* **Bundled DB** — a published database snapshot ships with the extension for immediate local lookup on first install
* **Snapshot staging** — each update is written in chunks to an inactive IndexedDB store and count-checked before a short metadata transaction switches the active pointer; the previous snapshot remains active on staging failure
* **Non-destructive v1 migration** — existing users keep the legacy `cases` store active until the first complete v2 snapshot is ready
* **Batch lookup** — content scripts read the active pointer and all requested keys in one IndexedDB readonly transaction, so a batch cannot mix old and new snapshots
* **Bundled DOM Adapters** — chatbot and law.go.kr selectors come only from packaged `data/adapters.json`; corrections ship through Web Store updates

---

## GitHub Actions Serverless Pipeline

The backend data pipeline runs as a serverless cron job on GitHub Actions, scheduled daily at 22:00 KST (UTC 13:00):

```text
Trusted state job ──→ isolated-secret crawl job ──→ Trusted finalize job
  R2 download          law.go.kr API       SQLite backup + R2 state pointer
                       BUPGOGAE_API_KEY     object → manifest → mirror publish
                       (no R2/Telegram)     separate Telegram-only notification
```

### State Synchronization (R2)

Because GitHub Actions operates in an ephemeral environment, `master.db` and the durable `failed_dates.json` retry backlog are synchronized through Cloudflare R2 before and after each execution. State upload uses the SQLite backup API to include committed WAL content, verifies the snapshot, and in normal incremental mode requires at least 100,000 precedents plus historical, recent, and Constitutional Court coverage before any R2 write. A partial state is allowed only by the trusted manual `full_bootstrap=true` workflow path. The uploader writes immutable generation-scoped DB/backlog objects, preserves the validated old pointer as bounded `previous.json`, and updates `current.json` last. Download validates the complete current pair and falls back to the complete previous pair if the pointer, object, checksum, SQLite schema, or backlog is damaged; neither candidate can partially replace local state. Missing baseline state fails closed, and a full historical bootstrap is available only through the explicit manual boolean input. Do **not** apply a blanket age-expiration rule to `bupgogae/state/generations/`: after a prolonged outage it could delete a generation still referenced by `current.json` or `previous.json`. Garbage collection is safe only when a separate verified procedure first protects both pointers and at least one additional validated generation, then deletes objects not in that protected set. Without such a procedure, retain all generations; the pipeline intentionally does not delete them so a failed run cannot erase the last-known-good recovery state.

A failed page remains in the backlog. The crawler is stopped by an OS-level 75-minute timeout inside the 90-minute job budget so the `always()` resume-artifact step normally has time to preserve DB/WAL/backlog state. The run may back up resume state, but it does not publish a user-facing DB or manifest unless every scheduled/backlog item completed successfully.

### CI trust boundary

No marketplace WARP action or manually provisioned WireGuard identity runs in the crawl job. A short checked-in script downloads the newest client from Cloudflare's official Ubuntu 24.04 apt repository and accepts it only when the repository's `InRelease` index is signed by the pinned Cloudflare signing-key fingerprint and the package matches that signed index's SHA-256; no fixed client version is pinned, so a release removed from Cloudflare's pool cannot stop the run. The last verified package and its signed index are kept in a GitHub Actions cache and are used, after the same signature and SHA-256 checks, only when the repository cannot be reached; a cache miss or a failed check fails closed. The script then creates an anonymous ephemeral consumer registration, selects MASQUE, and fails closed unless `cdn-cgi/trace` reports an active WARP route. `WARP_PRIVATE_KEY` and any replacement Cloudflare credential are therefore unnecessary. An authorized repository owner must first review Cloudflare's Application Terms and set the non-secret repository variable `CLOUDFLARE_WARP_TOS_ACCEPTED=true`; the workflow will not install or register the client otherwise. The PR smoke runs a local-proxy connection on a separate GitHub-hosted runner with no repository secrets, so it does not replace the runner's default route or DNS. The daily crawler uses the same verified client in local-proxy mode. Only law.go.kr requests use the SOCKS5 proxy; GitHub access, R2 publication and notifications retain the normal network route.

The official package starts `warp-svc` as a privileged daemon, which remains alive while the crawler uses WARP. It is therefore an explicit part of the crawl job's trusted computing base and could technically observe the later law.go.kr API-key process; ending the setup step alone is not a process-isolation boundary. Only `BUPGOGAE_API_KEY` is available to the crawler step, and the workflow deletes the ephemeral registration and stops the daemon immediately after crawling. R2 and Telegram credentials remain in separate jobs/steps and are never available on the WARP runner. Production Python dependencies, including transitives, are exact-version and wheel-hash locked, and the Docker base image is digest-pinned.

Residual trust is explicit: the GitHub-hosted runner, pinned official GitHub Actions, Ubuntu package archive, Cloudflare's signing key and the packages it signs, Python wheel artifacts, and Cloudflare WARP service remain in the trusted computing/network base. Package availability, consumer-registration limits, route changes, Cloudflare outages, and law.go.kr 403/429 responses can still stop the crawler. WARP is not anonymity technology and does not guarantee a chosen egress country. The durable higher-isolation replacement is a controlled Korean/allowed-egress ephemeral runner or a minimal law.go.kr relay with job-scoped authentication; adopting either requires external infrastructure and credential authority outside this repository. Until then, route verification fails closed and those failures require operational monitoring. The trusted finalize job checks the SQLite state, raw/gzip equality, payload size, and full record schema before publication, but it cannot independently prove the semantic correctness of every upstream public record.

### Docker/NAS state modes

Normal mode requires a healthy existing `/app/data/master.db` and preserves the current mounted volume for incremental updates. A new or empty Docker/NAS volume is not initialized implicitly; run the historical bootstrap flag once, review that it completes, and use normal mode thereafter:

```sh
# Existing healthy master.db volume: normal incremental run
docker compose -f docker-compose.crawler.yml run --rm crawler

# New empty volume only: explicit full historical bootstrap
docker compose -f docker-compose.crawler.yml run --rm crawler --full-bootstrap
```

The equivalent direct command for a new local data directory is `python pipeline/crawler_runner.py --data-dir ./pipeline/data --full-bootstrap`. Do not add this flag to a recurring schedule; after a successful bootstrap, omit it so the existing `master.db` remains the incremental baseline.

### Date-Modulus Scheduler

Instead of scanning all dates daily, the crawler uses a **3-tier modulus strategy** to distribute the scanning load:

| Tier | Window | Modulus | Dates/Day |
|------|--------|--------|-----------|
| T1 | 1948–1999 | `date_offset % 56` | ~366 |
| T2 | 2000–year-before-last | `date_offset % 15` | ~609 |
| T3 | Last year–today | Full scan (every day) | ~445 |

This scans ~1,420 dates/day (~21 min) while covering the full historical range every 56 days at most.

### Data Quality: Serial Blacklist

The crawler maintains a `blacklist.json` of 326 known-bad serial numbers (corrupted court names, garbled case numbers from the API). Blacklisted serials are:
- **Skipped during UPSERT** — prevents bad data from entering master.db
- **Pre-seeded with corrections** — corrupted records were manually corrected and backfilled via seeddata

### Tooltip Links

Green (found-in-DB) badges use the public serial identifier to request or link to the corresponding `law.go.kr` page. The badge reports a database match, not a guarantee about authenticity or the surrounding answer.

## Directory Structure

```text
.github/
└── workflows/
    └── daily-pipeline.yml      # GHA Serverless Cron Scheduler

extension/
├── background/
│   └── db-sync.js              # Service Worker — IndexedDB sync via R2
├── content/
│   ├── adapters/               # Site-specific DOM adapters
│   │   ├── base-adapter.js     #   SiteAdapter base class
│   │   └── registry.js         #   Inline adapters & Hostname → adapter mapping
│   ├── case-regex.js           # Case number extraction & validation
│   ├── precedent-badge.js      # Four-state inline badge + tooltip
│   ├── sidebar.js              # Shadow DOM sidebar for case law documents
│   └── bupgogae-content.js     # Main controller (adapter-agnostic)
├── popup/                      # Extension popup UI (enable/disable toggle)
├── icons/                      # Extension icons (16/48/128 px)
├── data/                       # Bundled case law database and selectors
└── manifest.json               # Chrome Extension Manifest V3

pipeline/
├── api.py                      # 법제처 API client
├── compress.py                 # Shared case-number/date compression and code maps
├── master_db.py                # SQLite master DB with blacklist
├── crawler_runner.py               # Crawler orchestrator (date-modulus)
├── sync_state.py               # Local ↔ R2 serverless state synchronizer
├── upload_r2.py                # R2 upload helper
└── blacklist.json              # 326 known-bad serial numbers
```

## Adding a New Platform

To add support for a new chatbot, update the bundled configuration, registry, and manifest, then ship a Web Store update.

1. Add the CSS response selectors to `extension/data/adapters.json`:
```json
"hosts": {
  "newsite.com": "newsite"
},
"adapters": {
  "newsite": {
    "responseSelectors": [
      "[data-role=\"assistant\"] .prose",
      ".response-container"
    ]
  }
}
```

2. Add a row to `SITE_DEFS` in `extension/content/adapters/registry.js`:
```javascript
{ adapterName: 'NewSiteAdapter', siteId: 'newsite', displayName: 'New Site AI', hosts: ['newsite.com'] },
```
3. Add the host to the static `matches` and `host_permissions` in `extension/manifest.json`, then run registry and DOM fixture tests.
