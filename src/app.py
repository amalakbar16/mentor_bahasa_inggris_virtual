import asyncio
import os
import time
from datetime import date, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from loguru import logger
from telegram import Update
from telegram.constants import ChatAction, ParseMode
from telegram.error import BadRequest, TelegramError
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
    Defaults,
    MessageHandler,
    filters,
)
from telegram.request import HTTPXRequest

import src.core.env as env
from src.agents.lead import LeadAgent
from src.core.format import to_telegram_markdown
from src.repository.chat_repository import ChatRepository

# Inisialisasi Zona Waktu & Konfigurasi Bot
timezone = ZoneInfo("Asia/Jakarta")
bot_config = Defaults(tzinfo=timezone)

chat_repository = ChatRepository()
lead_agent = LeadAgent()


async def _reply_markdown_safe(message, text: str) -> None:
    """Kirim pesan dengan format MarkdownV2, dengan fallback aman ke teks biasa
    jika parsing Markdown gagal atau terjadi kendala format.
    """
    if not text:
        return

    # Telegram memiliki batas 4096 karakter per pesan; gunakan 4000 sebagai batas aman per chunk
    chunks = [text[i : i + 4000] for i in range(0, len(text), 4000)]
    for chunk in chunks:
        try:
            formatted = to_telegram_markdown(chunk)
            await message.reply_text(formatted, parse_mode=ParseMode.MARKDOWN_V2)
        except Exception as e:
            logger.warning(
                f"MarkdownV2 parsing gagal ({e}), mengirim dalam mode teks biasa"
            )
            await message.reply_text(chunk, parse_mode=None)


async def _send_artifacts(update: Update, artifacts_data) -> None:
    """Kirim file artifact (audio listening / dokumen laporan PDF) yang dihasilkan ke pengguna."""
    if not artifacts_data or not update.message:
        return

    items = (
        artifacts_data.data
        if hasattr(artifacts_data, "data")
        else artifacts_data
    )
    if not isinstance(items, list):
        return

    for item in items:
        if not isinstance(item, dict):
            continue

        artifact_path = item.get("path") or item.get("artifact")
        caption = item.get("caption")
        if not artifact_path:
            continue

        path = Path(artifact_path)
        if not path.exists():
            logger.warning(
                f"Artifact file tidak ditemukan di disk: {artifact_path}"
            )
            continue

        suffix = path.suffix.lower()

        try:
            if suffix in [".wav", ".mp3", ".m4a", ".aac"]:
                caption_text = (
                    caption
                    or "🎧 Dengarkan rekaman latihan listening berikut ini, lalu jawab pertanyaannya."
                )
                with open(path, "rb") as audio_file:
                    try:
                        formatted_caption = to_telegram_markdown(caption_text)
                        await update.message.reply_audio(
                            audio=audio_file,
                            title="Listening Practice",
                            performer="Mentor Bahasa Inggris Virtual",
                            caption=formatted_caption,
                            parse_mode=ParseMode.MARKDOWN_V2,
                        )
                    except BadRequest:
                        audio_file.seek(0)
                        await update.message.reply_audio(
                            audio=audio_file,
                            title="Listening Practice",
                            performer="Mentor Bahasa Inggris Virtual",
                            caption=caption_text,
                            parse_mode=None,
                        )

            elif suffix in [".ogg", ".opus"]:
                with open(path, "rb") as voice_file:
                    await update.message.reply_voice(
                        voice=voice_file,
                        caption=caption,
                        parse_mode=None,
                    )

            elif suffix == ".pdf":
                with open(path, "rb") as doc_file:
                    await update.message.reply_document(
                        document=doc_file,
                        filename=path.name,
                        caption=caption or "📄 Laporan Pembelajaran Terlampir",
                        parse_mode=None,
                    )

            else:
                with open(path, "rb") as doc_file:
                    await update.message.reply_document(
                        document=doc_file,
                        filename=path.name,
                        caption=caption,
                        parse_mode=None,
                    )

            logger.info(f"Berhasil mengirim artifact: {path.name}")

        except Exception as e:
            logger.error(f"Gagal mengirim artifact '{artifact_path}': {e}")


async def start_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler untuk perintah /start: mendaftarkan user baru dan memberikan sambutan interaktif."""
    user = update.effective_user
    chat = update.effective_chat
    if not user or not update.message or not chat:
        return

    user_id = user.id
    username = user.username or user.first_name or f"User_{user_id}"
    chat_id = chat.id

    try:
        chat_repository.save_user(
            user_id=user_id,
            username=username,
            chat_id=chat_id,
        )
    except Exception as e:
        logger.warning(f"Gagal menyimpan user ke Supabase ({e})")

    welcome_message = (
        f"👋 Halo, *{username}*!\n\n"
        "Selamat datang di **Mentor Bahasa Inggris Virtual** 🎓\n\n"
        "Saya adalah asisten AI personal Anda untuk meningkatkan kemampuan bahasa Inggris. "
        "Berikut hal yang bisa Anda lakukan bersama saya:\n\n"
        "💬 **Latihan Percakapan & Grammar:**\n"
        "Kirim teks bahasa Inggris untuk diperiksa atau diajak ngobrol, contoh:\n"
        "• _\"Periksa: I goes to school yesterday\"_\n"
        "• _\"Berikan saya tips belajar bahasa Inggris\"_\n\n"
        "📝 **Latihan Soal (Reading, Writing, Listening):**\n"
        "Minta jenis latihan yang diinginkan, contoh:\n"
        "• _\"Buatkan soal reading tentang teknologi\"_\n"
        "• _\"Saya mau latihan listening\"_\n\n"
        "🎙️ **Latihan Speaking (Voice Note):**\n"
        "Kirim rekaman suara (voice note) dalam bahasa Inggris. Saya akan mengevaluasi pelafalan dan memberikan saran.\n\n"
        "📊 **Laporan Belajar Mingguan:**\n"
        "Ketik `/report` kapan saja untuk mencetak rekapitulasi progres belajar Anda dalam bentuk dokumen PDF.\n\n"
        "Silakan mulai dengan menyapa atau langsung kirim pertanyaan Anda!"
    )

    await _reply_markdown_safe(update.message, welcome_message)


async def report_command(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler untuk perintah /report: membuat rekapitulasi evaluasi belajar dan mengirimkannya dalam format PDF."""
    user = update.effective_user
    chat = update.effective_chat
    if not user or not update.message or not chat:
        return

    user_id = user.id
    username = user.username or user.first_name or f"User_{user_id}"
    loading_msg = None

    try:
        await context.bot.send_chat_action(
            chat_id=chat.id, action=ChatAction.UPLOAD_DOCUMENT
        )
        loading_msg = await update.message.reply_text(
            "📊 Sedang menganalisis riwayat latihan dan mencetak laporan PDF..."
        )

        today = date.today()
        start = today - timedelta(days=7)
        start_date = start.strftime("%Y-%m-%d")
        end_date = today.strftime("%Y-%m-%d")

        report_file_path = await asyncio.to_thread(
            lead_agent.handle_report,
            user_id=user_id,
            username=username,
            start_date=start_date,
            end_date=end_date,
        )

        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass

        report_path = Path(report_file_path)
        if report_path.exists():
            with open(report_path, "rb") as pdf_file:
                await update.message.reply_document(
                    document=pdf_file,
                    filename=f"laporan-belajar-{username}.pdf",
                    caption=f"📋 Laporan Belajar Periode {start_date} s/d {end_date}",
                    parse_mode=None,
                )
            logger.success(
                f"Laporan PDF berhasil dikirim ke user {username} ({user_id})"
            )
        else:
            await update.message.reply_text(
                "⚠️ File laporan tidak ditemukan. Pastikan Anda sudah memiliki riwayat latihan."
            )

    except Exception as e:
        logger.error(f"Error pada report_command user {user_id}: {e}")
        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass
        await update.message.reply_text(
            "❌ Terjadi kendala saat menyusun laporan belajar. Silakan coba kembali."
        )


async def handle_text(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler untuk seluruh pesan teks: memproses interaksi dengan LeadAgent."""
    user = update.effective_user
    chat = update.effective_chat
    if not user or not update.message or not chat:
        return

    message_text = update.message.text
    if not message_text or not message_text.strip():
        return

    cleaned_text = message_text.strip()
    if len(cleaned_text) > 4000:
        await update.message.reply_text(
            "⚠️ Pesan terlalu panjang. Mohon kirimkan pesan maksimal 4.000 karakter."
        )
        return

    user_id = user.id
    loading_msg = None

    try:
        # Tampilkan aksi mengetik di chat
        await context.bot.send_chat_action(
            chat_id=chat.id, action=ChatAction.TYPING
        )
        loading_msg = await update.message.reply_text(
            "⏳ Sedang dipikirkan dan diproses..."
        )

        # Jalankan eksekusi AI di thread pool agar tidak memblokir event loop
        result = await asyncio.to_thread(
            lead_agent.handle_send_message,
            user_id=user_id,
            message_text=cleaned_text,
        )

        answer_text = result.get("text", "")
        artifacts_data = result.get("artifacts", [])

        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass

        # Kirim jawaban teks AI
        await _reply_markdown_safe(update.message, answer_text)

        # Kirim artifact tambahan jika ada (misal: audio listening)
        if artifacts_data:
            await _send_artifacts(update, artifacts_data)

    except Exception as e:
        logger.error(f"Error pada handle_text user {user_id}: {e}")
        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass
        await update.message.reply_text(
            "❌ Maaf, terjadi kendala saat memproses pesan Anda. Silakan coba lagi."
        )


async def handle_voice(
    update: Update, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Handler untuk pesan suara (Voice Note): mengunduh audio OGG dan mengevaluasi speaking dengan Gemini."""
    user = update.effective_user
    chat = update.effective_chat
    if not user or not update.message or not chat or not update.message.voice:
        return

    user_id = user.id
    loading_msg = None

    env.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    temp_ogg_path = (
        env.OUTPUT_DIR / f"voice-{user_id}-{int(time.time() * 1000)}.ogg"
    )

    try:
        await context.bot.send_chat_action(
            chat_id=chat.id, action=ChatAction.RECORD_VOICE
        )
        loading_msg = await update.message.reply_text(
            "🎙️ Mendengarkan dan mengevaluasi rekaman suaramu..."
        )

        # Download voice file dari Telegram
        voice_file = await update.message.voice.get_file()
        await voice_file.download_to_drive(custom_path=str(temp_ogg_path))

        # Evaluasi rekaman suara dengan Gemini di thread pool
        evaluation_result = await asyncio.to_thread(
            lead_agent.handle_send_voice,
            user_id=user_id,
            audio_file_path=str(temp_ogg_path),
        )

        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass

        await _reply_markdown_safe(update.message, evaluation_result)

    except Exception as e:
        logger.error(f"Error pada handle_voice user {user_id}: {e}")
        if loading_msg:
            try:
                await loading_msg.delete()
            except Exception:
                pass
        await update.message.reply_text(
            "❌ Maaf, gagal memproses rekaman suara Anda. Pastikan suara terdengar jelas lalu coba kembali."
        )
    finally:
        # Bersihkan file rekaman suara sementara
        temp_ogg_path.unlink(missing_ok=True)


async def error_handler(
    update: object, context: ContextTypes.DEFAULT_TYPE
) -> None:
    """Global error handler untuk menangani exception yang tidak tertangkap di level handler."""
    logger.error(
        f"Unhandled Telegram exception: {context.error}", exc_info=context.error
    )

    if isinstance(update, Update) and update.effective_message:
        try:
            await update.effective_message.reply_text(
                "❌ Terjadi kesalahan pada sistem. Silakan coba kembali sesaat lagi."
            )
        except Exception:
            pass


def run() -> None:
    """Inisialisasi dan jalankan bot Telegram dengan polling update."""
    proxy_url = os.getenv("TELEGRAM_PROXY") or os.getenv("HTTPS_PROXY") or os.getenv("HTTP_PROXY")

    # Konfigurasi timeout HTTP request yang tangguh terhadap latensi jaringan
    request_config = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=30.0,
        write_timeout=30.0,
        pool_timeout=10.0,
        proxy=proxy_url,
    )

    get_updates_request_config = HTTPXRequest(
        connection_pool_size=8,
        connect_timeout=30.0,
        read_timeout=60.0,
        write_timeout=30.0,
        pool_timeout=10.0,
        proxy=proxy_url,
    )

    app = (
        Application.builder()
        .token(env.TELEGRAM_BOT_TOKEN)
        .request(request_config)
        .get_updates_request(get_updates_request_config)
        .defaults(bot_config)
        .build()
    )

    # Registrasi command handlers
    app.add_handler(CommandHandler("start", start_command))
    app.add_handler(CommandHandler("report", report_command))

    # Registrasi message handlers
    app.add_handler(
        MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text)
    )
    app.add_handler(MessageHandler(filters.VOICE, handle_voice))

    # Registrasi global error handler
    app.add_error_handler(error_handler)

    logger.info(
        "🤖 Mentor Bahasa Inggris Virtual (Telegram Bot) siap dan mulai beroperasi..."
    )
    app.run_polling(
        allowed_updates=Update.ALL_TYPES,
        timeout=30,
        bootstrap_retries=5,
    )
