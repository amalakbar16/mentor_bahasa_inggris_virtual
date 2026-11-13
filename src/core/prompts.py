import src.core.env as env

from pathlib import Path
from functools import lru_cache
from supabase import Client, create_client


@lru_cache
def load_instruction(name: str):
    """ Baca file instruksi berdasarkan nama file, contoh: load_instruction('agent-lead')"""

    path = env.INSTRUCTIONS_DIR / f"{name}.md"

    if not path.exists():
        raise FileNotFoundError(
            f"file instruksi tidak ditemukan: {path} \n"
            f"cek nama file di {env.INSTRUCTIONS_DIR}"
        )

    return path.read_text(encoding="utf-8")
    
# saat memanggil function load_instruction("agent-lead"), kenapa tidak perlu menulis .md, misal agent-lead.md??
# Karena di dalam function sudah ada kode f"{name}.md" yang otomatis menambahkan ekstensi .md di belakang nama yang Anda masukkan.