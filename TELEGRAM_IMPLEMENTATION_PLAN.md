# 🤖 Telegram Integration Implementation Plan
### Mentor Bahasa Inggris Virtual — `python-telegram-bot v22`

> **Status Saat Ini:** Sistem berjalan via CLI (`src/app_cli.py`). Integrasi Telegram sudah dipersiapkan sebagian di `src/app.py` namun belum selesai dan belum aktif.
>
> **Tujuan:** Menyelesaikan dan mengaktifkan bot Telegram secara penuh agar `main.py` menjalankan bot Telegram, bukan CLI.

---

## 📋 Daftar Isi

1. [Ringkasan Masalah yang Ditemukan](#1-ringkasan-masalah-yang-ditemukan)
2. [Arsitektur Target](#2-arsitektur-target)
3. [Fase 1 — Perbaikan Bug & Typo](#fase-1--perbaikan-bug--typo)
4. [Fase 2 — Implementasi Handler Telegram](#fase-2--implementasi-handler-telegram)
5. [Fase 3 — Pengiriman Artifact (Audio & PDF)](#fase-3--pengiriman-artifact-audio--pdf)
6. [Fase 4 — Aktifkan Telegram sebagai Entry Point](#fase-4--aktifkan-telegram-sebagai-entry-point)
7. [Fase 5 — Error Handling & UX](#fase-5--error-handling--ux)
8. [Urutan Pengerjaan & Checklist](#urutan-pengerjaan--checklist)
9. [Contoh Kode Referensi](#contoh-kode-referensi)

---

## 1. Ringkasan Masalah yang Ditemukan

Berikut adalah semua bug, typo, dan bagian yang belum selesai dari codebase yang perlu diperbaiki:

| # | File | Masalah | Keterangan |
|---|------|---------|------------|
| 1 | `src/core/env.py` baris 35 | **Typo variabel** | `TELEGERAM_BOT_TOKEN` → seharusnya `TELEGRAM_BOT_TOKEN` |
| 2 | `src/app.py` baris 38 | **`.build` tanpa `()`** | Pemanggilan builder tidak akan menginstansiasi `Application`, harus `.build()` |
| 3 | `src/app.py` baris 42–46 | **Handler belum didefinisikan** | `start_command`, `handle_text`, `handle_voice` belum ada implementasinya |
| 4 | `src/app.py` baris 43 | **Command report salah handler** | `CommandHandler("report", start_command)` seharusnya ke `report_command` |
| 5 | `src/agents/lead.py` baris 90 | **Variabel `voice_file_path` tidak terdefinisi** | Parameter fungsi adalah `audio_file_path`, tapi di body dipakai `voice_file_path` |
| 6 | `src/agents/lead.py` baris 101 | **Typo nama fungsi** | `handel_report` → seharusnya `handle_report` |
| 7 | `src/repository/chat_repository.py` baris 40–45 | **Sintaks `save_user` salah** | `result = { self.supabase... }` membungkus query dalam `set`, bukan meng-eksekusinya |
| 8 | `main.py` baris 1 | **Import ke CLI, bukan Telegram** | `import src.app_cli as app` harus diganti ke `src.app` setelah Telegram selesai |

---

## 2. Arsitektur Target

```
User di Telegram
      │
      ▼
┌─────────────────────────────────────────────────────┐
│               src/app.py  (Telegram Bot Layer)       │
│                                                     │
│  /start  → start_command()   → Pesan sambutan       │
│  /report → report_command()  → Generate & kirim PDF │
│  Teks    → handle_text()     → LeadAgent + artifacts │
│  Voice   → handle_voice()    → Download OGG →       │
│                                 evaluate_speaking()  │
└─────────────────────────────────────────────────────┘
      │                        │
      ▼                        ▼
┌───────────────┐    ┌──────────────────────────┐
│  LeadAgent    │    │  Artifact Dispatcher      │
│  (src/agents/ │    │  (dalam handle_text)      │
│   lead.py)    │    │  - Kirim audio (.wav)     │
│               │    │  - Kirim dokumen (.pdf)   │
└───────────────┘    └──────────────────────────┘
      │
      ▼
┌────────────────────────────────┐
│  Supabase (chat_histories,     │
│  chat_users, artifacts)        │
└────────────────────────────────┘
```

**Flow pesan teks:**
```
User kirim teks
  → handle_text() dipanggil
  → Kirim "⏳ Sedang diproses..." (agar user tidak menunggu diam)
  → Panggil lead_agent.handle_send_message(user_id, text)
  → Ambil result["text"] dan result["artifacts"]
  → Kirim result["text"] sebagai pesan Telegram (MarkdownV2)
  → Loop artifacts → kirim audio/dokumen sesuai kind
```

**Flow voice note:**
```
User kirim voice note
  → handle_voice() dipanggil
  → Download file OGG dari Telegram ke folder tmp lokal
  → Panggil lead_agent.handle_send_voice(user_id, path_ogg)
  → Kirim hasil evaluasi sebagai pesan teks
```

**Flow /report:**
```
User kirim /report
  → report_command() dipanggil
  → Kirim "⏳ Sedang membuat laporan..."
  → Hitung start_date (7 hari lalu) & end_date (hari ini)
  → Panggil lead_agent.handle_report(user_id, username, start_date, end_date)
  → Kirim file PDF laporan ke user
```

---

## Fase 1 — Perbaikan Bug & Typo

> **Estimasi:** 15–20 menit  
> **Resiko:** Rendah — hanya perbaikan sintaks dan nama variabel

### 1.1 — Perbaiki Typo di `src/core/env.py`

**File:** `src/core/env.py` baris 35

```python
# SEBELUM (salah)
TELEGERAM_BOT_TOKEN = _required_env("TELEGRAM_BOT_TOKEN")

# SESUDAH (benar)
TELEGRAM_BOT_TOKEN = _required_env("TELEGRAM_BOT_TOKEN")
```

> ⚠️ **Penting:** Semua referensi ke `env.TELEGERAM_BOT_TOKEN` di `src/app.py` juga harus diubah menjadi `env.TELEGRAM_BOT_TOKEN`.

---

### 1.2 — Perbaiki Sintaks `save_user` di `src/repository/chat_repository.py`

**File:** `src/repository/chat_repository.py` baris 40–45

```python
# SEBELUM (salah — membungkus query dalam set, tidak dieksekusi)
result = {
    self.supabase.table("chat_users")
    .insert({
        "user_id": user_id, "username": username, "chat_id": chat_id
    })
}

# SESUDAH (benar — query dieksekusi dengan .execute())
self.supabase.table("chat_users").insert({
    "user_id": user_id,
    "username": username,
    "chat_id": chat_id,
}).execute()
```

---

### 1.3 — Perbaiki Bug di `src/agents/lead.py`

**1.3a — Perbaiki nama variabel di `handle_send_voice`** (baris 90):

```python
# SEBELUM (salah — variabel tidak terdefinisi)
def handle_send_voice(self, user_id: int, audio_file_path: str):
    ...
    evaluation_speaking_result = services.evaluate_speaking(
        voice_file_path=voice_file_path  # ❌ tidak ada variabel ini
    )

# SESUDAH (benar)
def handle_send_voice(self, user_id: int, audio_file_path: str):
    ...
    evaluation_speaking_result = services.evaluate_speaking(
        voice_file_path=audio_file_path  # ✅ gunakan parameter yang ada
    )
```

**1.3b — Perbaiki typo nama fungsi `handel_report`** (baris 101):

```python
# SEBELUM (typo)
def handel_report(self, user_id: int, username: str, start_date: str, end_date: str):

# SESUDAH (benar)
def handle_report(self, user_id: int, username: str, start_date: str, end_date: str):
```

**1.3c — Tambahkan `save_message` untuk response di `handle_send_message`:**

Saat ini, fungsi `handle_send_message` menyimpan pesan user, tapi **tidak menyimpan jawaban model** ke database. Tambahkan ini setelah mendapatkan `answer`:

```python
# Di handle_send_message, setelah answer = response.text
self.chat_repository.save_message(
    user_id=user_id,
    role="model",
    message_text=answer
)
```

---

## Fase 2 — Implementasi Handler Telegram

> **Estimasi:** 45–60 menit  
> **File Target:** `src/app.py`

Ini adalah fase utama. Isi penuh `src/app.py` yang harus dibuat:

### 2.1 — Handler `/start`

Fungsi ini dipanggil saat user pertama kali membuka bot atau mengetik `/start`.  
Tugasnya:
1. Simpan data user ke tabel `chat_users` via `chat_repository.save_user()`
2. Kirim pesan sambutan

```python
async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name
    chat_id = update.effective_chat.id

    # Simpan user baru ke database (fungsi sudah handle jika user sudah ada)
    chat_repository.save_user(
        user_id=user_id,
        username=username,
        chat_id=chat_id,
    )

    await update.message.reply_text(
        f"👋 Halo, *{username}*\\!\n\n"
        "Selamat datang di *Mentor Bahasa Inggris Virtual* 🎓\n\n"
        "Apa yang bisa saya bantu hari ini?\n"
        "• Ketik pesan untuk mulai latihan\n"
        "• Kirim *voice note* untuk latihan speaking\n"
        "• Ketik /report untuk melihat laporan belajarmu",
    )
```

---

### 2.2 — Handler Teks (`handle_text`)

Ini adalah handler paling kompleks karena perlu menangani teks, menunggu proses AI, dan mengirim artifact.

```python
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    message_text = update.message.text

    # 1. Kirim pesan loading agar user tidak menunggu diam
    loading_msg = await update.message.reply_text("⏳ Sedang diproses\\.\\.\\.")

    try:
        # 2. Panggil LeadAgent
        result = lead_agent.handle_send_message(
            user_id=user_id,
            message_text=message_text,
        )

        answer_text = result["text"]
        artifacts_data = result["artifacts"]

        # 3. Hapus pesan loading
        await loading_msg.delete()

        # 4. Kirim jawaban teks (konversi ke MarkdownV2 Telegram)
        formatted_text = to_telegram_markdown(answer_text)
        await update.message.reply_text(formatted_text)

        # 5. Kirim artifact jika ada (audio / dokumen)
        await _send_artifacts(update, artifacts_data)

    except Exception as e:
        logger.error(f"Error handle_text user {user_id}: {e}")
        await loading_msg.edit_text("❌ Terjadi kesalahan. Silakan coba lagi.")
```

---

### 2.3 — Handler Voice Note (`handle_voice`)

Voice note dari Telegram dikirim dalam format `.ogg`. File perlu di-download terlebih dahulu ke folder lokal, lalu path-nya diteruskan ke `lead_agent.handle_send_voice()`.

```python
async def handle_voice(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id

    loading_msg = await update.message.reply_text("🎙️ Sedang mengevaluasi voice note\\.\\.\\.")

    try:
        # 1. Download file OGG dari Telegram
        voice_file = await update.message.voice.get_file()
        
        # Simpan ke folder output sementara
        env.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        ogg_path = env.OUTPUT_DIR / f"voice-{user_id}-{int(time.time())}.ogg"
        await voice_file.download_to_drive(str(ogg_path))

        # 2. Proses dengan LeadAgent
        result_text = lead_agent.handle_send_voice(
            user_id=user_id,
            audio_file_path=str(ogg_path),
        )

        # 3. Hapus file sementara setelah diproses
        ogg_path.unlink(missing_ok=True)

        # 4. Kirim hasil evaluasi
        await loading_msg.delete()
        formatted = to_telegram_markdown(result_text)
        await update.message.reply_text(formatted)

    except Exception as e:
        logger.error(f"Error handle_voice user {user_id}: {e}")
        await loading_msg.edit_text("❌ Gagal memproses voice note. Silakan coba lagi.")
```

---

### 2.4 — Handler `/report`

Hitung rentang 1 minggu terakhir dan panggil `handle_report`, lalu kirim PDF.

```python
async def report_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    user_id = user.id
    username = user.username or user.first_name

    loading_msg = await update.message.reply_text("📊 Sedang membuat laporan belajarmu\\.\\.\\.")

    try:
        # Hitung rentang 1 minggu terakhir
        today = date.today()
        start = today - timedelta(days=7)
        start_date = start.strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")

        # Generate laporan
        report_path = lead_agent.handle_report(
            user_id=user_id,
            username=username,
            start_date=start_date,
            end_date=end_date,
        )

        await loading_msg.delete()

        # Kirim file PDF
        with open(report_path, "rb") as pdf_file:
            await update.message.reply_document(
                document=pdf_file,
                filename=f"laporan-belajar-{username}.pdf",
                caption=f"📋 Laporan Belajar {start_date} s/d {end_date}",
            )

    except Exception as e:
        logger.error(f"Error report_command user {user_id}: {e}")
        await loading_msg.edit_text("❌ Gagal membuat laporan. Silakan coba lagi.")
```

---

## Fase 3 — Pengiriman Artifact (Audio & PDF)

> **Estimasi:** 20–30 menit

### 3.1 — Fungsi Helper `_send_artifacts`

Buat fungsi private di `src/app.py` yang membaca daftar artifact dari `result["artifacts"]` dan mengirimnya ke user via Telegram sesuai `kind`-nya.

```python
async def _send_artifacts(update: Update, artifacts_data):
    """Kirim artifact (audio/dokumen) ke user Telegram."""
    
    if not artifacts_data or not artifacts_data.data:
        return

    for item in artifacts_data.data:
        artifact_path = item.get("artifact")
        if not artifact_path:
            continue

        path = Path(artifact_path)
        if not path.exists():
            logger.warning(f"Artifact tidak ditemukan: {artifact_path}")
            continue

        suffix = path.suffix.lower()

        try:
            if suffix == ".wav":
                # Kirim sebagai audio voice message
                with open(path, "rb") as audio_file:
                    await update.message.reply_voice(
                        voice=audio_file,
                        caption="🎧 Dengarkan audio latihan listening ini, lalu jawab pertanyaannya\\.",
                    )

            elif suffix == ".pdf":
                with open(path, "rb") as pdf_file:
                    await update.message.reply_document(
                        document=pdf_file,
                        filename=path.name,
                        caption="📄 Dokumen terlampir",
                    )

            else:
                # Fallback: kirim sebagai dokumen generik
                with open(path, "rb") as f:
                    await update.message.reply_document(document=f, filename=path.name)

        except Exception as e:
            logger.error(f"Gagal mengirim artifact {artifact_path}: {e}")
```

> **Catatan:** Telegram tidak menerima `.wav` langsung sebagai voice message (harus OGG/Opus). Namun `reply_audio()` bisa menerima `.wav` sebagai pesan audio biasa. Pertimbangkan menggunakan `reply_audio()` sebagai alternatif jika `reply_voice()` gagal.

---

### 3.2 — Perbaikan Flow Artifact di `LeadAgent`

Saat ini `handle_send_message` hanya menyimpan path artifact ke database lalu memanggil `get_last_artifact_by_user_id`. Ini cukup, tapi perlu dipastikan bahwa `result["artifacts"]` yang dikembalikan benar-benar mengandung data yang bisa diakses `_send_artifacts`.

Tambahkan juga artifact dalam `result` dari `handle_send_voice` agar konsisten:

```python
# Di handle_send_voice (lead.py), ubah return value
return {
    "text": evaluation_speaking_result,
    "artifacts": []  # speaking tidak menghasilkan artifact file
}
```

---

## Fase 4 — Aktifkan Telegram sebagai Entry Point

> **Estimasi:** 10 menit

### 4.1 — Perbaiki Fungsi `run()` di `src/app.py`

```python
def run():
    app = (
        Application.builder()
        .token(env.TELEGRAM_BOT_TOKEN)   # ✅ Perbaiki typo
        .defaults(bot_config)
        .build()                          # ✅ Tambahkan ()
    )

    # Register handler
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("report", report_command))   # ✅ Perbaiki nama handler
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    logger.info("🤖 Mentor Bahasa Inggris Virtual — Bot Telegram aktif!")
    app.run_polling(allowed_updates=Update.ALL_TYPES, timeout=30)
```

---

### 4.2 — Ubah Entry Point di `main.py`

```python
# SEBELUM
import src.app_cli as app

# SESUDAH
import src.app as app

def main():
    app.run()

if __name__ == "__main__":
    main()
```

---

## Fase 5 — Error Handling & UX

> **Estimasi:** 20–30 menit

### 5.1 — Global Error Handler

Tambahkan handler untuk error tak terduga agar tidak crash diam-diam:

```python
async def error_handler(update: object, context: ContextTypes.DEFAULT_TYPE):
    logger.error(f"Unhandled exception: {context.error}", exc_info=context.error)

    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Terjadi kesalahan tidak terduga\\. Tim kami akan segera memperbaikinya\\."
            )
        except Exception:
            pass

# Daftarkan di run():
app.add_error_handler(error_handler)
```

---

### 5.2 — Pesan "Typing..." (Chat Action)

Tambahkan indikator "sedang mengetik..." agar UX lebih natural, menggunakan `send_chat_action`:

```python
from telegram.constants import ChatAction

async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    # Kirim indikator "sedang mengetik" bersamaan dengan loading message
    await context.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action=ChatAction.TYPING
    )
    ...
```

---

### 5.3 — Guard untuk Pesan Kosong

Tambahkan validasi sederhana sebelum meneruskan ke AI:

```python
async def handle_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message_text = update.message.text.strip()
    
    if not message_text:
        return  # Abaikan pesan kosong
    
    if len(message_text) > 4000:
        await update.message.reply_text("⚠️ Pesan terlalu panjang\\. Maksimal 4000 karakter\\.")
        return
    ...
```

---

## Urutan Pengerjaan & Checklist

Kerjakan **secara berurutan** agar setiap fase bisa diuji sebelum lanjut ke fase berikutnya.

```
[x] Fase 1 — Perbaikan Bug & Typo
    [x] 1.1 Perbaiki typo TELEGERAM → TELEGRAM di env.py
    [x] 1.2 Perbaiki sintaks save_user di chat_repository.py
    [x] 1.3a Perbaiki nama variabel di handle_send_voice (lead.py)
    [x] 1.3b Perbaiki typo handel_report → handle_report (lead.py)
    [x] 1.3c Tambahkan save_message untuk jawaban model di handle_send_message

[x] Fase 2 — Implementasi Handler Telegram (src/app.py)
    [x] 2.1 Buat fungsi start_command()
    [x] 2.2 Buat fungsi handle_text()
    [x] 2.3 Buat fungsi handle_voice()
    [x] 2.4 Buat fungsi report_command()

[x] Fase 3 — Pengiriman Artifact
    [x] 3.1 Buat fungsi helper _send_artifacts()
    [x] 3.2 Pastikan return value handle_send_voice konsisten

[x] Fase 4 — Aktifkan Entry Point Telegram
    [x] 4.1 Perbaiki fungsi run() di src/app.py (typo token + tambah ())
    [x] 4.2 Ubah main.py → import src.app as app

[x] Fase 5 — Error Handling & UX
    [x] 5.1 Tambahkan global error_handler
    [x] 5.2 Tambahkan ChatAction.TYPING
    [x] 5.3 Tambahkan guard validasi pesan

[ ] Pengujian Akhir
    [ ] Jalankan: python main.py
    [ ] Test /start → sambutan muncul
    [ ] Test kirim pesan teks → AI menjawab
    [ ] Test kirim pesan minta latihan listening → audio terkirim
    [ ] Test kirim voice note → evaluasi speaking muncul
    [ ] Test /report → PDF laporan terkirim
    [ ] Test pesan error (AI mati) → pesan error yang ramah muncul
```

---

## Contoh Kode Referensi

### Struktur `src/app.py` Lengkap Setelah Implementasi

```python
# --- Imports ---
import time
from pathlib import Path
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.ext import (
    Application, CommandHandler, ContextTypes,
    Defaults, MessageHandler, filters,
)
from loguru import logger

import src.core.env as env
from src.agents.lead import LeadAgent
from src.repository.chat_repository import ChatRepository
from src.core.format import to_telegram_markdown

# --- Inisialisasi ---
timezone = ZoneInfo("Asia/Jakarta")
bot_config = Defaults(parse_mode=ParseMode.MARKDOWN_V2, tzinfo=timezone)
chat_repository = ChatRepository()
lead_agent = LeadAgent()

# --- Handler Functions ---
async def start_command(...): ...
async def handle_text(...): ...
async def handle_voice(...): ...
async def report_command(...): ...
async def error_handler(...): ...
async def _send_artifacts(...): ...  # private helper

# --- Entry Point ---
def run():
    app = Application.builder().token(env.TELEGRAM_BOT_TOKEN).defaults(bot_config).build()
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("report", report_command))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text))
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))
    app.add_error_handler(error_handler)
    logger.info("🤖 Bot Telegram aktif!")
    app.run_polling(allowed_updates=Update.ALL_TYPES, timeout=30)
```

---

> **Catatan Teknis — Format Audio Telegram**
>
> Telegram secara native hanya memutar voice note dalam format **OGG/Opus**. File `.wav` yang dihasilkan oleh `services.listening_exercise()` dapat dikirim lewat `reply_audio()` (bukan `reply_voice()`) agar tetap dapat diputar user sebagai pesan audio.  
> Jika ingin tampil sebagai voice circle (bubble suara), perlu konversi `.wav` → `.ogg` menggunakan library seperti `pydub` atau `ffmpeg`.

---

*Dokumen ini dibuat berdasarkan analisis mendalam terhadap codebase pada tanggal 13 November 2026.*

