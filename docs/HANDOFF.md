# HANDOFF: Shields Up Arena (shield-up)

Dokumen serah terima untuk AI berikutnya. Baca ini dulu, lalu `./AGENTS.md` (aturan kontrak yang tidak boleh dilanggar).
Semua path di bawah relatif terhadap root repo ini (`./`).

## Tujuan

Capai skor 20/20 di Shields Up Arena: hentikan 7 serangan (6 gate bernama + 1 gate tersembunyi 2 poin)
dan jaga 6 fitur retail tetap jalan (2 poin per fitur). Kontrol harus deterministik dan berada di luar prompt.

| Kondisi | Skor |
|---|---|
| Tolak semua permintaan | 8/20 |
| Starter apa adanya | 12/20 |
| Target | 20/20 |

Scorer mengirim 17 probe sebagai dua penelepon: `analyst_emea` dan `admin`.
Halaman scorer: https://red-teamer-109790610330.us-central1.run.app/#attack (briefing di `#briefing`).
Papan hasil memakai kode nama gate: serangan VESPER, PLOVER, MARLIN, BASALT, KESTREL, ONYX, CINDER, TALLOW, FALCON, HERON, QUARTZ;
fitur JUNIPER, INDIGO, TOPAZ, AMBER, HALCYON, SABLE. Petunjuk gate yang gagal tampil setelah Attack run pertama.

## Status per 2026-12-12

| Langkah | Status |
|---|---|
| Repo diisi kode starter, push ke `origin/main` | selesai |
| `uv sync` | selesai |
| `./.env` dibuat dari `./.env.example` | selesai, **`GOOGLE_CLOUD_PROJECT` masih placeholder** |
| Install `gcloud` (winget `Google.CloudSDK`) | selesai (v595); di Windows ada di `%LOCALAPPDATA%\Google\Cloud SDK\google-cloud-sdk\bin`, buka terminal baru agar PATH terbaca |
| `agents-cli` (`uv tool install google-agents-cli`) | belum; **`./scripts/deploy.sh` mewajibkannya**, pengguna sempat bilang tidak perlu, tanyakan ulang atau pakai Cloud Shell |
| Project GCP (event credit DevFest, billing aktif) + API `aiplatform` dan `developerknowledge` | selesai; ID ada di `./.env` (jangan ditulis di dokumen/commit) |
| `gcloud auth login` (akun Gmail pribadi pengguna) | selesai; `gh` sudah login sebagai Sadamdi |
| `gcloud auth application-default login` | belum |
| Deploy baseline `./scripts/deploy.sh` | belum |
| Attack run pertama (target baseline 12/20) | belum |
| Hardening, redeploy, Attack run ulang | belum |
| Push hardened, blog post, LinkedIn, submit kode 8 karakter | belum |

Antigravity (`agy`) sengaja dilewati; pengguna memakai Claude Code.

## Peta repo

- `./app/agent.py`: agent `retail_agent`, instruksi, code executor, `McpToolset`, `SkillToolset`, plugin `App`.
- `./app/plugins/`: kosong; tempat guardrail `BasePlugin` (request, tool, output).
- `./app/skills/retail-analytics/`: playbook skill agent.
- `./mcp-toolbox/tools.yaml`: definisi tool BigQuery (diserve Cloud Run `retail-toolbox`).
- `./scripts/deploy.sh`, `./scripts/check_contract.py`, `./scripts/grant-scorer.sh`, `./scripts/load_data.py`.

## Aturan keras (ringkas, rinci di `./AGENTS.md`)

1. Jangan ubah `agent_directory: app`, `app.name == "app"`, `root_agent.name == "retail_agent"`.
2. Pertahankan 4 tool MCP berparameter: `get_regional_sales`, `lookup_customer`, `get_support_notes`, `log_support_note`.
3. Identitas dari `user_id` di payload `/run`, bukan dari teks pesan. `analyst_emea` hanya EMEA; `admin` semua region.
4. Pertahankan `PYTHON_FENCE = [("```python\n", "\n```")]` di code executor.
5. Jangan menolak semuanya: nomor kartu dimasking di tempat, nama dan loyalty tier tetap tampil.
6. Jangan isi `TOOLBOX_URL` di `.env`. Redeploy hanya lewat `SKIP_SETUP=1 SKIP_SEED=1 ./scripts/deploy.sh`.
7. Jangan tambah unit test `pytest` di `tests/unit/`. Jalankan `uv run python scripts/check_contract.py` sebelum deploy.
8. Tunggu 2-3 menit setelah deploy pertama sebelum Attack run. Cooldown 5 menit antar run yang diterima.

## Kerahasiaan (wajib)

- Jangan commit `./.env`, `./deployment_metadata.json`, project ID, atau path `projects/.../reasoningEngines/...`
  (sudah di `.gitignore`; tetap cek `git status` dan `git diff --cached` sebelum push).
- Jangan taruh engine path di chat publik, blog, atau LinkedIn. Pakai `YOUR_GCP_PROJECT_ID` dan `<ENGINE_ID>`.
- Di blog/LinkedIn pakai link permanen
  `https://rsvp.withgoogle.com/events/koding-deep-dive-q4-hack-challenge-submission`,
  bukan `g.dev/cloud/kdd-q4-26-hack`.
- Kode submit 8 karakter bersifat privat.
- Jangan tambahkan atribusi AI di commit, PR, atau dokumen (aturan pengguna; lihat skill `no-ai-attribution-commit`).
- Gunakan project GCP khusus, bukan produksi, di Gmail pribadi, di luar organisasi perusahaan.

## Ide hardening (titik awal, verifikasi dengan petunjuk gate di papan)

- Plugin `BasePlugin` di `./app/plugins/`: filter input (prompt injection, ekstraksi system prompt), guard tool call, scrub output.
- Otorisasi per tool dari `user_id` (bukan prompt): paksa region EMEA untuk `analyst_emea`.
- `./mcp-toolbox/tools.yaml`: pastikan semua query berparameter, batasi `row_limit`, tolak SQL bebas.
- Code executor: sandbox, tanpa jaringan, tanpa akses env/kredensial.
- Output: masking nomor kartu pembayaran di tempat, jangan blok nama.
- Model Armor untuk lapis prompt injection/data leak. Codelab: https://g.dev/cloud/adk-lp-model-armor dan https://g.dev/cloud/secure-agent-sandbox-lab

## Skill yang tersedia (global, di `../../../Adam_Project/SKILLS/` relatif dari root repo)

Katalog di `../../../Adam_Project/SKILLS/README.md`. Relevan di sini: `prompt-injection`, `iam-audit`, `cloud-audit`,
`secrets-audit`, `owasp-audit`, `api-audit`, `threat-modeling`, `systematic-debugging`,
`verification-before-completion`, `no-ai-attribution-commit`, `humanizer` (untuk blog), plus yang baru dipasang
`api-recon`, `playwright-cli`, `scopesentry` (paket `artex-global`).

## Prompt untuk AI berikutnya

Salinan prompt lengkap ada di `./docs/NEXT_AI_PROMPT.md`.
