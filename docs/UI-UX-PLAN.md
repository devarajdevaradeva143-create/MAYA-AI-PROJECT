# Maya Windows App - UI/UX Plan

> Status: partly implemented (updated 2026-12-20).
>
> **Done (neon-glass redesign, 2026-12-11 -> 2026-12-20):** the shell
> (sidebar + header), Chat, Voice, Monitoring and Settings pages are built to
> the blue-neon glassmorphism mockups (`58075.png`, `58032.png`) and the System
> Monitor v2.5 layout: navy immersive backgrounds, cyan (#00E5FF) glow, glass
> panels, gradient bubbles, 60-second neon charts. Tokens and QSS live in
> `theme.py` (`NEON_*`), reusable widgets in `app/ui/widgets/glass.py`.
> **Still in the older style:** PC Control, Phone Remote, English Teacher and
> Security pages.
> **Still open from this plan (P2/P3):** UI scale 100/115/130%, sidebar
> collapse (`Ctrl+B`), command palette (`Ctrl+K`), motion/contrast polish and a
> manual real-screen visual pass.
> Everything else in this plan - calm microcopy, honest system state,
> accessibility, keyboard rules - still applies. Sections below are the
> 2026-12-05 audit snapshot, kept for reference.
> Scope: `WINDOWS APPLICATION/windows` only. Mobile app and voice/model quality are separate.
> Audit basis: current PySide6 code (`app/ui/`), 31 Windows test files.

## 1. Goal

Maya should feel like a calm, private classmate - not an AI control panel.

The Windows app already has the right pieces: chat, voice, PC control, monitoring,
phone remote, English teacher, security, settings. The problem is presentation:
too many equal-weight pages, developer copy, raw inputs, and inconsistent
feedback. This plan keeps the architecture and fixes the experience in layers.

Success means:

- Chat is the home screen and the fastest path to everything.
- Every screen has one clear primary action.
- System state (local / cloud / offline / permission) is always honest.
- Destructive actions are explicit, safe by default, and explain what will happen.
- Keyboard-only use is possible end to end.
- The UI never shows developer phase text, placeholder glyphs, or raw errors.

## 2. Current state audit

| Area | Current | Main UX problems |
|---|---|---|
| Shell | Sidebar + header + stacked pages | 8 equal nav items; Settings appears twice (sidebar + gear); emoji icons render inconsistently; footer says "LAN only" even though WAN remote exists |
| Header | Page title + status chip + gear | Title repeats the active nav item; status chip is small and easy to miss |
| Chat | Streaming, stop, retry, persona, history | No timestamps, copy, regenerate, or per-message retry; blank empty state; mic disabled with stale "Phase 4" tooltip; technical banners ("Lemonade", "Gemini"); automatic cloud fallback without an explicit consent step |
| PC Control | Raw "Action" text box + Run | Developer tool feel; no quick actions; no preview of what will run; permission dialog is generic |
| Monitoring | Laptop / phone / disk cards, 2s polling | Flat hierarchy; no thresholds or trends; no "last updated"; weak phone section |
| Voice | Orb, language/voice, transcript | Orb label is literally `??` in code; wake label says "name pending"; states (idle/listening/thinking/speaking) are not visible |
| English Teacher | Lesson grid, AI lesson, answer box | Lesson progress and feedback are visually weak; no daily/next-step guidance |
| Security | PIN / Hello / voiceprint cards, audit | "Unknown" status everywhere; destructive reset is not visually separated; no recovery guidance |
| Settings | One 61 KB scroll page, many sections | No in-page navigation or search; long scroll; save feedback is inconsistent; no restart-required indicator |
| Dialogs | `QMessageBox` | Generic buttons and copy; destructive confirmations look the same as normal ones |
| Empty states | `PlaceholderPage` + phase copy | Internal build language visible to users |
| Accessibility | Some focus styles, tooltips | Icon-only buttons lack accessible names; status is color-only in places; no UI scale option |

### Quick code references

- `app/ui/main_window.py` - `PAGE_HINTS` still contains "arrive in Phase 3/4/...".
- `app/ui/sidebar.py` - 8 flat `NAV_ITEMS`, emoji labels, "LAN only" footer.
- `app/ui/pages/chat_page.py` - mic tooltip "Voice input arrives in Phase 4"; automatic `_start_stream(..., cloud=True)` on local failure.
- `app/ui/pages/voice_page.py` - `QPushButton("??")`; stale wake-status text.
- `app/ui/pages/settings_page.py` - single scroll page; switch is a styled `QPushButton`.
- `app/ui/widgets/message_bubble.py` - text + source only; no actions or time.
- `app/ui/theme.py` - dark/light palettes and QSS already centralized; extend, do not fork.

## 3. Design principles

1. **Maya is a person, not a panel.** Conversation is the product; tools are secondary.
2. **Calm surface, honest system.** Show local/cloud/offline state quietly but never fake it.
3. **One decision per dialog.** Destructive actions have one clear question, safe default, danger styling.
4. **Tanglish-first microcopy.** Short, warm, human. Technical names only in details.
5. **Keyboard complete.** Every action reachable without a mouse; shortcuts are discoverable.
6. **Offline by default.** Local is the default story; cloud is an explicit, visible choice.
7. **No dead ends.** Every error has one next action; every empty state has a start action.

## 4. Information architecture

Keep the existing route keys (`chat`, `voice`, `pc`, `monitor`, `phone_remote`,
`teacher`, `security`, `settings`) so tests and controllers stay stable.
Change only the visual grouping.

### Sidebar groups

| Group | Items | Notes |
|---|---|---|
| Primary | Chat, Voice, Control, Monitor | Daily use, top of sidebar |
| Connect | Phone Remote | Network/paired-device flows |
| Learn | English Teacher | Secondary, still one click |
| Bottom | Security, Settings | Pinned above the footer |

- Rename "PC Control" to **Control** (key stays `pc`).
- Remove Settings from the scrollable nav list; pin it at the bottom.
- Keep the header gear as a shortcut to Settings.
- Sidebar width 232 px; active item uses a soft primary pill + left accent bar.
- Footer shows version + real connection state (`Offline`, `LAN`, `Internet`), not a hardcoded "LAN only".
- Sidebar collapse (icon-only, 64 px) is P2, keyboard shortcut `Ctrl+B`.

### Header

- Left: page title only (no duplicate of the nav label if it is redundant).
- Center: nothing.
- Right: status chip (dot + text + tooltip) and Settings gear.
- Status states: `Local ready`, `Cloud mode`, `Engine offline`, `Permission needed`.
- Clicking the status chip opens a small popover: active model, backend, last check, "Fix" action.

## 5. Design system v2

Extend `app/ui/theme.py`; keep one QSS source and never hardcode colors in pages.

### Tokens

| Token group | Values |
|---|---|
| Spacing | 4, 8, 12, 16, 24, 32 |
| Radius | 8 (small), 12 (control), 16 (card), 24 (pill) |
| Type | 12 caption, 14 body, 16 subtitle, 20 title, 28 display; weights 400/600/700 |
| Font | `Segoe UI Variable`, fallback `Segoe UI` |
| Semantic colors | `surface_alt`, `overlay`, `focus`, `danger_surface`, `success_surface`, `warning_surface` |
| Motion | 120 ms ease-out hover, 180 ms page fade, streaming caret blink |
| Focus | 2 px primary outline, 2 px offset, visible on all interactive controls |

Keep the current dark/light palettes; add the missing semantic tokens and use
purple only for primary actions and active navigation. Reduce large saturated
surfaces.

### Components to add

Create `app/ui/components/` (or extend `widgets/`) with reusable pieces:

| Component | API / behavior |
|---|---|
| `Button` | variants: primary, secondary, ghost, danger; sizes sm/md; loading state; accessible name |
| `IconButton` | required `accessible_name`; 36x36 minimum; tooltip |
| `Card` | title, subtitle, actions slot, optional status |
| `StatusChip` | state + label + optional dot; tooltip detail |
| `Banner` | info/warn/error/success + one action + dismiss |
| `Toast` | bottom-right, 4 s, undo action optional |
| `ConfirmDialog` | title, body, consequence list, primary-safe, danger variant, default Cancel |
| `EmptyState` | icon, title, body, primary action |
| `Skeleton` | line/card placeholders for engine and monitor loading |
| `SectionHeader` | title + description + optional action |
| `Sparkline` | tiny CPU/RAM history line, no dependency |
| `Stepper` | 3-step flow for phone connection |

### Icons

Replace emoji navigation with bundled monochrome SVG icons:

- Add `app/ui/assets/icons/*.svg` + `app/ui/icons.py` helper returning `QIcon`.
- Use one icon family, 20 px nav / 16 px inline, currentColor via QSS or generated pixmap.
- Keep text labels; icons never stand alone without an accessible name.
- No runtime downloads and no new network dependency.
- Fallback: if an icon is missing, use a plain text label, never `??`.

### Microcopy rules

- Prefer: "Local model offline. Start Lemonade and retry." over raw exception text.
- Chat never says "cloud fallback" without showing a visible chip first.
- Destructive dialogs state the consequence: "This closes Chrome. Unsaved work may be lost."
- Remove all "Phase X", "not implemented", "arrives in" text from user-facing UI.

## 6. Screen-by-screen

### 6.1 Chat (home)

Layout: header row (persona pill, model chip, New chat) -> transcript -> composer.

- Persona: pill with current persona name; menu for switch; switching warns only when a conversation exists.
- Model chip: `Local` or `Cloud (Gemini)` with tooltip showing model/backend. Click opens status popover.
- Transcript:
  - day dividers and per-message time;
  - hover actions: Copy, Regenerate (last assistant reply only);
  - streaming caret and "Maya is typing..." status;
  - scroll-to-bottom floating button when not at bottom;
  - message max width responsive (min(620, 72% of page)).
- Empty state: short greeting + 3 Tanglish suggestion chips ("Enna panra?", "Chrome open pannu", "Volume kammi pannu").
- Composer:
  - auto-grow 56-160 px;
  - character count appears near the limit;
  - mic enabled when voice is available, disabled with a clear tooltip when not;
  - Enter sends, Shift+Enter newline, Esc stops generation;
  - Send button becomes Stop while generating, with a visible progress state.
- Cloud consent:
  - add `cloud.fallback` setting: `ask` (default), `auto`, `never`;
  - when local fails and fallback is `ask`, show an inline consent card: "Local model failed. Gemini-ku anuppalama? Only this message is sent.";
  - never auto-send to cloud silently.
- Banners: plain language, one action (Retry / Open Settings / Switch to local).
- History: P2 adds a conversation list drawer with rename/delete; current `New chat` stays.

### 6.2 Voice

- Replace the `??` orb with a real mic icon and a state ring.
- States: Idle, Listening, Thinking, Speaking, Error; text label under the orb.
- Show live transcript before sending; allow edit/cancel.
- Language and voice selectors stay; add a short "Test voice" button.
- Wake section: clap count, name wake, enable toggle, and current status; remove "name pending".
- Transcript list gets timestamps and a copy action.

### 6.3 Control (PC)

- Top: natural-language input "Enna pannanum?" with a Run button (secondary path, not the hero).
- Quick action grid (2 rows x 3):
  - Open app, Close app, Volume, Brightness, Wi-Fi/Bluetooth, Files.
- Each action opens a compact form with the target field and a permission preview.
- Permission preview shows: action, target, scope, and "Allow once / Always / Cancel".
- Recent activity list (last 10) with status icons and timestamps; full log in a drawer.
- Destructive actions use the danger variant and require explicit confirmation; shutdown/restart keep the 30 s delay and show a countdown.

### 6.4 Monitoring

- Primary row: CPU, RAM, Disk, Battery - value, unit, sparkline, threshold color.
- Secondary row: GPU, NPU, uptime, network.
- Header: "Updated 2s ago" + pause/resume.
- Pause polling when the page is hidden (verify current behavior).
- Phone devices section: name, battery, connection state, last seen, unpair action.
- Empty state when no phone is paired: "Phone-ai connect pannu" with a link to Phone Remote.

### 6.5 English Teacher

- Lesson cards with level, duration, progress, and a clear "Start" action.
- Daily card: one recommended lesson and a streak counter.
- Exercise view: question, answer box, Submit, Hear word, feedback with correct answer and short explanation.
- Feedback uses success/error surfaces, never only color.
- Back to lessons is always visible; progress persists.

### 6.6 Phone Remote (Connect)

- Replace the flat form with a 3-step stepper:
  1. Start server (status, port, firewall hint).
  2. Pair phone (IP or QR, PIN, trust state).
  3. Control (screen, input, files, session quality).
- Permission request card: 60 s countdown, Allow/Deny, clear scope, default Deny.
- Connection quality chip: Excellent / Fair / Poor with latency.
- Session actions: Stop, Reconnect, Fullscreen.
- Errors: one plain-language cause and one action (Retry, Open firewall help, Check Wi-Fi).

### 6.7 Security

- Three status cards: PIN lock, Windows Hello, Voiceprint.
- Each card: state badge (On / Off / Not set up), short explanation, primary action.
- Destructive zone at the bottom: Reset voiceprint, Remove PIN; danger styling and typed confirmation where needed.
- Audit log: table with time, event, result; filter by event type.
- Lock screen keeps current behavior; add clear error copy and attempt count.

### 6.8 Settings

Status: two-pane shell shipped 2026-12-20 (`app/ui/pages/settings_page.py`,
Settings QSS in `app/ui/theme.py`).

- Left in-page nav (General, AI Engine, Connections, Phone Server, Internet P2P)
  with a live search box; sections live in one scroll workspace so nav clicks
  jump/scroll and update the active button, while QR visibility tests keep
  working.
- Right content uses glass cards/rows in dark theme and clean cards in light
  theme, semantic status tones (ok / warn / error) without changing status
  wording, and metadata chips for model/backend/SAS/pending controls.
- Sticky bottom action bar: status line, "Unsaved changes" chip for staged
  appearance/startup edits, Open backups folder, and primary Save settings.
- Engine/cloud/connection switches persist immediately and revert on write
  errors; theme/startup values save together; QR expiry stays at 2 minutes.
- Search filters both section headings and card text, with a clear no-match
  state and disabled non-matching nav items.
- Still open from the wider plan: inline validation for paths/API keys/ports,
  "Restart required" chip if future settings need it, Test key action, fallback
  mode selector, allowed roots editor, and extra sections (Voice, Files &
  Permissions, Advanced) when those settings exist.

### 6.9 Dialogs and toasts

- All confirmations use `ConfirmDialog`, not raw `QMessageBox`.
- Default button is always the safe choice; danger action is right-aligned and red.
- Add undo toast for reversible file actions (move to Recycle Bin, rename).
- Long-running actions show a progress row, not a modal freeze.

## 7. Key flows

### First run

1. Welcome (name + local/private promise).
2. Theme choice (System / Dark / Light).
3. Engine check (local model status; skip allowed).
4. Optional cloud setup (explicit, skippable).
5. Done -> Chat empty state.

### Permission confirmation

1. Action requested (from chat or Control).
2. Preview card: action, target, scope, risk.
3. Buttons: Cancel (default), Allow once, Always allow (not for destructive).
4. Result toast + activity log entry.

### Local failure -> cloud consent

1. Local stream fails.
2. Inline banner: "Local model offline. Enna pannalam?"
3. Options: Retry local, Use Gemini (sends only this message), Open Settings.
4. Remember choice only if the user selected the setting explicitly.

### Delete file

1. Resolve target and list matching items.
2. Confirm with count, path, and "Move to Recycle Bin" wording.
3. Execute, show undo toast.
4. Permanent delete requires a separate explicit confirmation.

## 8. Accessibility and keyboard

- Every icon-only button gets `setAccessibleName` and a tooltip.
- Focus visible on all buttons, inputs, switches, nav items, and dialogs.
- Minimum hit target 36x36; nav rows 40 px.
- Status never conveyed by color alone: dot + text label.
- Contrast target WCAG AA (4.5:1 body text).
- UI scale setting: 100% / 115% / 130% (P2).
- Reduced motion respects the OS setting; page fades are optional.
- Keyboard map:
  - `Ctrl+1..6` navigate primary/group items
  - `Ctrl+,` Settings
  - `Ctrl+N` new chat
  - `Ctrl+K` command palette (P2)
  - `Esc` stop generation / close dialog
  - `Ctrl+Enter` send (in addition to Enter)

## 9. Implementation roadmap

### P0 - Quick wins (0.5-1 day)

- Remove all stale "Phase X" and "not implemented" copy: `main_window.PAGE_HINTS`, chat mic tooltip, voice wake label.
- Fix `voice_page.py` `??` orb; use a real icon/label.
- Add accessible names to icon-only buttons (gear, mic, orb).
- Replace generic `QMessageBox` confirmations with `ConfirmDialog` for PC/security destructive actions.
- Add chat message time + Copy action; add scroll-to-bottom button.
- Add chat empty state with 3 suggestion chips.
- Update tests for copy/empty state.

Files: `app/ui/pages/chat_page.py`, `voice_page.py`, `pc_page.py`,
`security_page.py`, `main_window.py`, `widgets/message_bubble.py`,
`theme.py`, tests `test_chat_page.py`, `test_ui_shell.py`.

### P1 - Shell, Chat, Settings (3-4 days)

- Sidebar grouping + bottom-pinned Security/Settings + real connection footer.
- Header status chip popover.
- Chat redesign: persona pill, model chip, hover actions, regenerate, cloud consent card, composer auto-grow.
- Settings two-column layout + sticky save bar done 2026-12-20; inline validation still open.
- Component library: Button, IconButton, Card, StatusChip, Banner, Toast, ConfirmDialog, EmptyState.
- Icon assets + `icons.py`.

Files: `sidebar.py`, `main_window.py`, `chat_page.py`, `settings_page.py`,
new `app/ui/components/*`, new `app/ui/icons.py`, `assets/icons/*`,
tests `test_ui_shell.py`, `test_chat_page.py`, new `test_ui_components.py`.

### P2 - Control, Monitoring, Voice, Phone, Security (4-5 days)

- Control quick actions + permission preview + recent activity.
- Monitor thresholds, sparklines, pause on hide, phone section.
- Voice orb states + transcript edit + wake status.
- Phone 3-step stepper + quality chip + permission countdown.
- Security status cards + danger zone + audit filters.
- Command palette (`Ctrl+K`) and sidebar collapse.
- UI scale setting.

### P3 - Polish (1-2 days)

- Motion pass (hover, page fade, streaming caret).
- Dark/light contrast audit and screenshots.
- Docs update (`docs/WINDOWS-APP.md`, `docs/STATUS.md`, this plan).
- Manual smoke checklist: chat, voice, control, monitor, phone, security, settings.

## 10. Test plan

- Existing Windows suite must stay green (31 test files; last recorded 161 passed - re-verify before P0).
- New `test_ui_components.py`: button variants, dialog default-safe, toast, chip states.
- Extend `test_chat_page.py`: empty state, copy, regenerate, cloud consent (ask/auto/never), scroll button.
- Extend `test_pages_wired.py`: grouped nav, bottom-pinned Settings, no phase copy.
- Extend `test_settings_repository.py`: new `cloud.fallback` and `ui.scale` keys with defaults.
- New `test_voice_page.py`: orb state label, no `??`, accessible name.
- New `test_control_page.py`: quick action opens form, permission preview, destructive default safe.
- No real shutdown/restart in tests; mock services.
- Manual visual checklist for both themes at 100% and 130% scale.

## 11. Acceptance criteria

- No visible developer copy ("Phase", "not implemented", "arrives in").
- No `??` or missing glyph in any page at default font.
- Chat: send, stop, retry, copy, regenerate, empty state, cloud consent all work.
- Control: open an app through quick actions in <= 3 clicks.
- Settings: change theme and engine switch in <= 2 clicks after opening Settings.
- Every icon-only control has an accessible name and tooltip.
- Status is never color-only.
- Destructive dialogs default to Cancel and use danger styling.
- Existing tests pass; new tests cover the changed pages.
- Both dark and light themes pass the visual checklist.

## 12. Open decisions

| # | Decision | Recommendation |
|---|---|---|
| 1 | Icon source: bundled SVG vs Unicode vs third-party icon font | Bundled SVG (offline, consistent, no dependency) |
| 2 | Sidebar: grouped vs flat | Grouped (Primary / Connect / Learn / Bottom) |
| 3 | Cloud fallback default | `ask` - explicit consent before any cloud send |
| 4 | English Teacher placement | Keep top-level under "Learn"; do not hide it |
| 5 | UI scale | Add 100/115/130% setting in P2 |

## 13. Not in scope

- Mobile app UI (separate plan).
- Voice model accuracy, STT/TTS engine changes.
- AI model quality and training.
- Internet remote/WAN implementation.
- Custom frameless window chrome.
- Heavy animation or illustration work.
