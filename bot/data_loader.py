"""
bot/data_loader.py
──────────────────
Loader data logbook universal (100% Python stdlib — tanpa pandas & tanpa credentials.json).

Mendukung 2 sumber data:
  1. File CSV lokal bawaan (data/omb.csv, data/7habits.csv) — default, langsung jalan offline/online.
  2. Link Google Sheets publik ("Anyone with the link") — otomatis unduh tab CSV tanpa API key.
"""

import csv
import io
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

EXPECTED_COLUMNS = [
    "Tanggal",
    "Jam Mulai",
    "Jam Selesai",
    "Jenis Kegiatan",
    "Deskripsi Kegiatan",
    "Tempat Pelaksanaan",
    "Dokumentasi",
]

SKIP_ROW_PATTERN = re.compile(r"^(TOTAL|JUMLAH|SUBTOTAL|TOTAL LEARNING HOURS)\b", re.IGNORECASE)


def extract_google_sheet_id(url_or_id: str) -> str:
    """
    Ekstrak Spreadsheet ID dari link Google Sheets penuh atau ID langsung.
    Contoh:
      https://docs.google.com/spreadsheets/d/1WWExHeR.../edit#gid=0  ->  1WWExHeR...
    """
    raw = (url_or_id or "").strip()
    if not raw:
        return ""
    match = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", raw)
    if match:
        return match.group(1)
    # Jika pengguna langsung menaruh ID spreadsheet (tanpa slash/spasi)
    if re.fullmatch(r"[a-zA-Z0-9_-]{20,}", raw):
        return raw
    return ""


def _detect_delimiter(sample_text: str) -> str:
    """
    Deteksi delimiter CSV (',' vs ';') secara akurat.
    Excel lokal Indonesia/Eropa sering menyimpan CSV dengan pemisah ';'.
    """
    lines = [ln for ln in sample_text.splitlines()[:5] if ln.strip()]
    for ln in lines:
        if "tanggal" in ln.lower():
            return ";" if ln.count(";") > ln.count(",") else ","
    joined = "\n".join(lines)
    return ";" if joined.count(";") > joined.count(",") else ","


def parse_csv_rows(csv_text: str, start_from_row: int = 1, source_label: str = "CSV") -> list[dict[str, str]]:
    """
    Parse teks CSV menjadi list of dict yang sudah dibersihkan:
      - Auto-detect baris header (baris 1 maupun baris 2 jika ada judul di atasnya)
      - Strip spasi berlebih pada nama kolom & isi sel
      - Forward-fill kolom Tanggal & Jenis Kegiatan yang di-merge
      - Buang baris kosong dan baris ringkasan (TOTAL / JUMLAH / TOTAL LEARNING HOURS)
    """
    if not csv_text or not csv_text.strip():
        log.warning(f"[Data] Sumber '{source_label}' kosong.")
        return []

    delimiter = _detect_delimiter(csv_text)
    reader = csv.reader(io.StringIO(csv_text), delimiter=delimiter)
    raw_rows = list(reader)
    if not raw_rows:
        return []

    # Cari baris header (baris yang memuat kolom 'Tanggal')
    header_idx = None
    for idx, row in enumerate(raw_rows[:10]):
        cleaned = [cell.strip().lower() for cell in row]
        if "tanggal" in cleaned:
            header_idx = idx
            break

    if header_idx is None:
        log.error(f"[Data] Kolom 'Tanggal' tidak ditemukan di header '{source_label}'.")
        return []

    headers = [cell.strip() for cell in raw_rows[header_idx]]
    data_rows = raw_rows[header_idx + 1 :]

    missing = [col for col in EXPECTED_COLUMNS if col not in headers]
    if missing:
        log.warning(f"[Data] Beberapa kolom tidak ditemukan di '{source_label}': {missing}")

    records: list[dict[str, str]] = []
    last_tanggal = ""
    last_jenis = ""

    for raw_row in data_rows:
        # Pad/trim agar sejajar dengan headers
        row_dict: dict[str, str] = {}
        non_empty = False
        for i, col_name in enumerate(headers):
            if not col_name:
                continue
            val = raw_row[i].strip() if i < len(raw_row) else ""
            row_dict[col_name] = val
            if val:
                non_empty = True

        if not non_empty:
            continue

        tanggal = row_dict.get("Tanggal", "").strip()
        if tanggal and SKIP_ROW_PATTERN.search(tanggal):
            continue

        # Forward-fill sel merge untuk Tanggal & Jenis Kegiatan
        if tanggal:
            last_tanggal = tanggal
        else:
            tanggal = last_tanggal
            row_dict["Tanggal"] = tanggal

        jenis = row_dict.get("Jenis Kegiatan", "").strip()
        if jenis:
            last_jenis = jenis
        else:
            row_dict["Jenis Kegiatan"] = last_jenis

        if not tanggal:
            continue

        # Lewati jika baris tidak punya deskripsi maupun jam (kemungkinan catatan kaki)
        if not row_dict.get("Deskripsi Kegiatan", "") and not row_dict.get("Jam Mulai", ""):
            continue

        records.append(row_dict)

    offset = max(0, int(start_from_row) - 1)
    if offset > 0:
        records = records[offset:]

    log.info(f"[Data] Berhasil memuat {len(records)} baris dari {source_label}")
    return records


def _fetch_public_sheet_csv(sheet_id: str, sheet_tab: str, timeout: int = 15) -> str:
    """Unduh satu tab Google Sheet publik sebagai CSV tanpa API key."""
    encoded_tab = urllib.parse.quote(sheet_tab)
    url = f"https://docs.google.com/spreadsheets/d/{sheet_id}/gviz/tq?tqx=out:csv&sheet={encoded_tab}"
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Mozilla/5.0 (compatible; IPB-Logbook-Filler/4.0)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        content_type = resp.headers.get("Content-Type", "").lower()
        body = resp.read().decode("utf-8-sig", errors="replace")
        # Jika sheet private, Google mengembalikan halaman HTML login, bukan CSV
        if "text/html" in content_type or body.lstrip().startswith("<!DOCTYPE html") or "<html" in body[:300].lower():
            raise PermissionError(
                "Google Sheet tidak bisa diakses secara publik. "
                "Pastikan izin Share sudah diubah ke 'Anyone with the link' (Viewer)."
            )
        return body


def _read_local_csv_text(csv_path: Path) -> str:
    """Baca file CSV lokal dengan dukungan UTF-8 BOM maupun encoding Excel Windows."""
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return csv_path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return csv_path.read_text(encoding="utf-8", errors="replace")


def load_activity_rows(
    activity_config: dict[str, Any],
    base_dir: Path,
    sheet_url: str = "",
    start_from_row: int = 1,
) -> list[dict[str, str]]:
    """
    Muat baris logbook untuk satu aktivitas.
    Prioritas:
      1. Link Google Sheet publik (jika diisi di settings.json / --sheet-url / wizard)
      2. Fallback otomatis ke file CSV lokal (`local_csv`)
    """
    sheet_tab = activity_config.get("sheet_tab", "")
    sheet_id = extract_google_sheet_id(sheet_url)

    if sheet_id and sheet_tab:
        try:
            log.info(f"[Data] Mengambil tab '{sheet_tab}' dari Google Sheet publik...")
            csv_text = _fetch_public_sheet_csv(sheet_id, sheet_tab)
            rows = parse_csv_rows(csv_text, start_from_row=start_from_row, source_label=f"Google Sheet '{sheet_tab}'")
            if rows:
                return rows
            log.warning(f"[Data] Tab '{sheet_tab}' di Google Sheet kosong, mencoba fallback CSV lokal...")
        except Exception as exc:
            log.warning(f"[Data] Gagal baca Google Sheet publik ({exc}). Fallback ke CSV lokal...")

    local_csv = activity_config.get("local_csv", "")
    if not local_csv:
        log.error(f"[Data] Field 'local_csv' belum diatur untuk aktivitas '{activity_config.get('nama_kegiatan', '?')}'")
        return []

    csv_path = Path(local_csv)
    if not csv_path.is_absolute():
        csv_path = base_dir / csv_path

    if not csv_path.exists():
        log.error(f"[Data] File CSV lokal tidak ditemukan: {csv_path}")
        return []

    csv_text = _read_local_csv_text(csv_path)
    return parse_csv_rows(csv_text, start_from_row=start_from_row, source_label=csv_path.name)
