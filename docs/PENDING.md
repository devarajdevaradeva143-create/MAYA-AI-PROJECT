# MAYA Project - Pending List

Updated: 2026-12-05

## In Progress

- [ ] 4B LoRA training on Kaggle (`dev2370/maya-4b-lora-train`)
  - Status: QUEUED for a GPU slot
  - Config: QLoRA 4-bit, r=16, alpha=32, max_len=1024, 2 epochs, 9.5h time guard
  - After completion: download the adapter, merge with Qwen3.5-4B, convert to GGUF Q4, test locally

## Pending - Needs Decisions / Info

- [ ] YouTube control method: browser automation, YouTube API, or media keys?
- [ ] Phone connection method: Phone Link, Bluetooth, or USB?
- [ ] Laptop and phone OS details (for OS-control commands)

## Pending - OS / Device Commands (not implemented)

- [ ] Connect laptop to phone
- [ ] Pair Bluetooth earbuds (adapter on/off is done)
- [ ] OCR (needs an OCR engine - tesseract not installed; Windows OCR evaluate pannanum)

## Deferred

- [ ] System prompt / persona review by Deva ("system prompt la latera pathukalam")

## Done

- [x] YouTube: `maya youtube open / search / play / pause / seek / close`
  - seek = focus the YouTube window + arrow keys (±5s per press); close asks permission
- [x] Personal check-in: `maya checkin add / list / summary` (offline JSON)
- [x] Focus mode: `maya focus start / status / stop / stats` (timer survives restarts)
- [x] Radio control: `maya radios status / wifi / bluetooth / airplane / location on|off`
  - Wi-Fi, Bluetooth adapter, airplane mode (admin venum), location (per-user)
  - Honest error when Windows needs administrator rights
- [x] Media control: `maya media play / pause / next / prev / stop / mute` (standard media keys, any player)
- [x] PC cleanup: `maya cleanup scan / delete` (allowlisted cache folders, 24h+ old files, list + confirm before delete)
- [x] Hardware details: `maya monitor hardware`
- [x] Storage details: `maya monitor storage`
- [x] Chrome open/search: `maya web open <url>`, `maya web search <query>`, `maya web fetch <url>`
- [x] System Monitoring
  - CPU / GPU / NPU usage, RAM, temperature, battery, network, SSD health
  - `maya monitor status / alerts / thresholds / start`; chat-la background loop
  - Windows temperature + SSD health via PowerShell/CIM, GPU usage via GPU Engine counters
  - Thresholds + interval + alert cooldown configurable in `settings.yaml` (`monitor:` section)
  - All-drive disk check, SSD health and network-down alerts, alert cooldown (5 min)
  - Tests: `JARVIS/custom/tests/test_monitor.py`
- [x] Persona updated: Maya, Deva's classmate and girlfriend (human persona)
- [x] 10k Tanglish dataset built and validated (`MAYA AI/training/data_10k/`)
- [x] Dataset uploaded to Kaggle (`dev2370/maya-10k-tanglish`, private)
- [x] Kaggle CLI installed and authenticated (OAuth, user `dev2370`)
