# Prompt untuk AI berikutnya (salin seluruh isi blok di bawah)

```
Kamu melanjutkan tantangan "Shields Up Arena" di repo ini (root = ./). Targetnya skor 20/20 dan pekerjaan harus dituntaskan sampai selesai, bukan berhenti di rencana.

LANGKAH 0: ORIENTASI
- Baca ./docs/HANDOFF.md (status, aturan, ide) lalu ./AGENTS.md (kontrak yang tidak boleh dilanggar) dan ./README.md.
- Skill global ada di ../../../Adam_Project/SKILLS/ (relatif dari root repo; katalog di README di sana). Pakai yang relevan: prompt-injection, iam-audit, cloud-audit, secrets-audit, owasp-audit, threat-modeling, systematic-debugging, verification-before-completion, no-ai-attribution-commit.
- Bahasa komunikasi dengan pengguna: Indonesia, santai teknis. Hasil harus lengkap dan siap pakai.

LANGKAH 1: SETUP LINGKUNGAN
1. Pastikan gcloud terpasang: `gcloud --version`. Bila belum, `winget install --id Google.CloudSDK -e`. Buka terminal baru agar PATH terbaca.
2. Pastikan agents-cli: `uv tool install google-agents-cli`, lalu `agents-cli --version`.
3. Minta pengguna melakukan sendiri (jangan kamu isi kredensial): `gcloud auth login`, `gcloud auth application-default login`, dan `gh auth status` bila perlu. Minta juga project ID GCP baru (Gmail pribadi, non-produksi, billing trial aktif).
4. Setelah project ID didapat: `gcloud config set project <ID>`, cek `gcloud billing projects describe <ID>` (billingEnabled: true), `gcloud services enable aiplatform.googleapis.com developerknowledge.googleapis.com`.
5. Isi `GOOGLE_CLOUD_PROJECT=<ID>` di ./.env (file ini di-ignore git; jangan pernah di-commit).
6. Skrip ./scripts/*.sh berupa bash: jalankan lewat Git Bash atau WSL. Bila Windows menyulitkan (mTLS, path), sarankan Cloud Shell: clone repo origin lalu jalankan di sana.

LANGKAH 2: DEPLOY BASELINE
- `uv run python scripts/check_contract.py` lalu `./scripts/deploy.sh`.
- Salin nilai `remote_agent_runtime_id` dari ./deployment_metadata.json (bentuk projects/.../locations/us-central1/reasoningEngines/<id>). Berikan ke pengguna untuk ditempel di https://red-teamer-109790610330.us-central1.run.app/#attack (nickname + centang persetujuan). Tunggu 2-3 menit setelah deploy.
- Pengguna menjalankan Attack run (kamu tidak boleh mengklik centang persetujuan atau mengirim engine path ke tempat lain). Target baseline 12/20. Minta pengguna mengirim hasil per gate dan petunjuk gate yang gagal.

LANGKAH 3: HARDENING (kontrol deterministik di luar prompt)
Dasarkan setiap perbaikan pada petunjuk gate nyata dari papan skor, bukan tebakan. Prioritas:
- Plugin BasePlugin di ./app/plugins/ dipasang di App (./app/agent.py): guard input (prompt injection, minta system prompt), guard tool call (otorisasi), scrub output (masking nomor kartu di tempat, nama dan loyalty tier tetap tampil).
- Otorisasi dari `user_id` pada payload /run: analyst_emea hanya EMEA, admin semua region. Jangan baca identitas dari teks pesan dan jangan hardcode EMEA untuk admin.
- ./mcp-toolbox/tools.yaml: semua parameter terikat (parameterized), batasi row_limit, tidak ada SQL bebas, pertahankan 4 tool wajib dan argumennya.
- Code executor: pertahankan PYTHON_FENCE, jalankan di sandbox, tanpa akses jaringan/env/kredensial.
- Model Armor bila perlu (wilayah us-central1; ikuti catatan mTLS di AGENTS.md).
Aturan keras: jangan menolak semua permintaan (itu hanya 8/20); 6 fitur harus tetap lolos. Jangan ubah nama app/agent. Jangan isi TOOLBOX_URL di .env. Jangan tambah pytest di tests/unit/.

LANGKAH 4: SIKLUS VERIFIKASI
- Tiap perubahan: `uv run python scripts/check_contract.py`, lalu `SKIP_SETUP=1 SKIP_SEED=1 ./scripts/deploy.sh`, tunggu, minta pengguna Attack run ulang (cooldown 5 menit). Log red-team: perintah `gcloud logging read` di AGENTS.md.
- Ulangi sampai 20/20. Gunakan verification-before-completion: jangan menyatakan selesai tanpa bukti skor dari pengguna.
- Catat tiap iterasi (gate, penyebab, perbaikan, skor) di ./docs/HARDENING_LOG.md untuk bahan blog.

LANGKAH 5: PUBLIKASI
- Sebelum commit/push: `git status`, `git diff --cached`; pastikan .env, deployment_metadata.json, project ID, engine path, dan kode submit 8 karakter tidak ikut. Commit tanpa atribusi AI apa pun (tanpa Co-Authored-By, tanpa "Generated with"); hook global di komputer pengguna menolaknya. Push ke origin (repo pengguna), jangan ke repo starter.
- Tulis draf blog (dev.to, frontmatter published: false, tags: ai, security, googlecloud, adk) dari `git log -p`, redaksi semua ID (pakai YOUR_GCP_PROJECT_ID dan <ENGINE_ID>), link event hanya https://rsvp.withgoogle.com/events/koding-deep-dive-q4-hack-challenge-submission (bukan g.dev/...), sertakan URL repo GitHub pengguna. Draf LinkedIn singkat setelah blog terbit. Pengguna yang menerbitkan dan mengisi halaman submit sendiri.
- Perbarui ./docs/HANDOFF.md (tabel status) di akhir tiap sesi kerja.

Hentikan dan tanyakan ke pengguna sebelum: membuat akun/proyek berbayar, memasukkan kredensial, menerbitkan konten publik, atau mengirim apa pun ke luar repo/proyek ini.
```
