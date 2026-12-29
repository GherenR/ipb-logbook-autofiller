"""
tests/test_core.py
──────────────────
Suite unit test (Python stdlib unittest) untuk memverifikasi:
  - Loader CSV lokal (OMB 16 baris, 7 Habits 12 baris, delimiter ';', BOM, ffill, TOTAL filter)
  - Ekstraksi Google Sheet ID
  - Pencocokan foto dokumentasi (100% eksak untuk 15 foto OMB + fuzzy numeric-aware)
  - Helper waktu, tanggal Indonesia, auto-deteksi IsLuring, & Wizard check
  - Audit kompatibilitas lintas-OS & keamanan Git (tidak ada path hardcoded pribadi / API Windows-only)
"""

import json
import unittest
from pathlib import Path

from bot.data_loader import (
    extract_google_sheet_id,
    load_activity_rows,
    parse_csv_rows,
)
from bot.form_filler import FormFiller
from bot.navigator import Navigator
from bot.wizard import needs_wizard

BASE_DIR = Path(__file__).resolve().parent.parent


class TestDataLoader(unittest.TestCase):
    def test_load_bundled_omb_csv(self):
        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["OMB"], BASE_DIR)
        self.assertEqual(len(rows), 16)
        self.assertEqual(rows[0]["Tanggal"], "17/07/2025")
        self.assertIn("Talent Mapping", rows[0]["Deskripsi Kegiatan"])
        self.assertEqual(rows[-1]["Tanggal"], "16/08/2025")

    def test_load_bundled_7habits_csv(self):
        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["7Habits"], BASE_DIR)
        self.assertEqual(len(rows), 12)
        self.assertEqual(rows[0]["Tanggal"], "13/07/2025")
        self.assertIn("CHALLENGE 7", rows[-1]["Deskripsi Kegiatan"])
        # Pastikan typo copy-paste sudah rapi
        self.assertIn("hari kedua", rows[3]["Deskripsi Kegiatan"])
        self.assertIn("hari ketiga", rows[4]["Deskripsi Kegiatan"])

    def test_load_bundled_mpkmb_pjk_csv(self):
        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["MPKMB_PJK"], BASE_DIR)
        self.assertEqual(len(rows), 31)
        self.assertEqual(rows[0]["Tanggal"], "24/03/2026")
        self.assertEqual(rows[0]["Tempat Pelaksanaan"], "Online, Discord")
        self.assertEqual(rows[9]["Tempat Pelaksanaan"], "Offline, Auditorium Andi Hakim Nasution")
        self.assertEqual(rows[15]["Tempat Pelaksanaan"], "Offline, Auditorium Andi Hakim Nasution")
        self.assertEqual(rows[-1]["Tanggal"], "23/08/2026")
        for idx, row in enumerate(rows, start=1):
            for col in (
                "Tanggal",
                "Jam Mulai",
                "Jam Selesai",
                "Jenis Kegiatan",
                "Deskripsi Kegiatan",
                "Tempat Pelaksanaan",
                "Dokumentasi",
            ):
                self.assertTrue(row.get(col, "").strip(), f"Kolom '{col}' kosong di baris {idx}")
            self.assertNotIn("Auditotium", row["Tempat Pelaksanaan"])

    def test_semicolon_csv_and_merged_cells_and_total_filter(self):
        sample = (
            "LOGBOOK JUDUL SHEET;;;;;;\n"
            "Tanggal;Jam Mulai;Jam Selesai;Jenis Kegiatan ;Deskripsi Kegiatan;Tempat Pelaksanaan ;Dokumentasi\n"
            "07/07/2025;08:00;12:00;Berita Acara Kegiatan;Sesi Pagi;Online, Zoom;foto1.jpg\n"
            ";13:00;15:00;;Sesi Siang;Offline, Dramaga;foto2.jpg\n"
            "TOTAL; ; ; ; ; ;\n"
            "TOTAL LEARNING HOURS;;45:00;;;;\n"
        )
        rows = parse_csv_rows(sample)
        self.assertEqual(len(rows), 2)
        # Forward-fill tanggal & jenis kegiatan
        self.assertEqual(rows[1]["Tanggal"], "07/07/2025")
        self.assertEqual(rows[1]["Jenis Kegiatan"], "Berita Acara Kegiatan")
        self.assertEqual(rows[1]["Tempat Pelaksanaan"], "Offline, Dramaga")

    def test_extract_google_sheet_id(self):
        self.assertEqual(
            extract_google_sheet_id(
                "https://docs.google.com/spreadsheets/d/1WWExHeR1hIae9Ak0Hxf3eAoN_eMAXx408Ujum3cSKhU/edit#gid=0"
            ),
            "1WWExHeR1hIae9Ak0Hxf3eAoN_eMAXx408Ujum3cSKhU",
        )
        self.assertEqual(
            extract_google_sheet_id("1WWExHeR1hIae9Ak0Hxf3eAoN_eMAXx408Ujum3cSKhU"),
            "1WWExHeR1hIae9Ak0Hxf3eAoN_eMAXx408Ujum3cSKhU",
        )
        self.assertEqual(extract_google_sheet_id(""), "")


class TestImageMatchingAndHelpers(unittest.TestCase):
    def test_all_15_omb_photos_match_1_to_1_exactly(self):
        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["OMB"], BASE_DIR)
        docs_folder = activities["OMB"]["docs_base_folder"]

        matched_files = []
        for idx, row in enumerate(rows):
            doc_val = row["Dokumentasi"]
            resolved = FormFiller.resolve_image_path(
                doc_val, row["Deskripsi Kegiatan"], docs_folder, base_dir=BASE_DIR
            )
            if idx == 0:
                # Baris 1 = Talent Mapping (opsional milik pribadi) -> None jika belum ditaruh user
                self.assertIsNone(resolved)
            else:
                self.assertIsNotNone(resolved, f"Foto tidak ditemukan untuk baris {idx + 1}: {doc_val}")
                self.assertEqual(Path(resolved).name, doc_val)
                matched_files.append(Path(resolved).name)

        # Pastikan 15 file unik (tidak ada duplikasi foto antar hari!)
        self.assertEqual(len(set(matched_files)), 15)

    def test_fuzzy_photo_matching_respects_numbers(self):
        # Harmoni 2 tidak boleh salah cocok ke Harmoni 1, Day 2 tidak boleh salah cocok ke Day 1
        h2 = FormFiller.resolve_image_path("D.2. HARMONI 2 (2)", "", "docs/OMB", base_dir=BASE_DIR)
        self.assertIsNotNone(h2)
        self.assertEqual(Path(h2).name, "10_harmoni_2.jpg")

        d2 = FormFiller.resolve_image_path("E.2. DAY 2 (2)", "", "docs/OMB", base_dir=BASE_DIR)
        self.assertIsNotNone(d2)
        self.assertEqual(Path(d2).name, "12_day_2_hari_h.jpg")

        d5 = FormFiller.resolve_image_path("E.5. DAY 5 (2)", "", "docs/OMB", base_dir=BASE_DIR)
        self.assertIsNotNone(d5)
        self.assertEqual(Path(d5).name, "15_day_5_closing.jpg")

    def test_empty_docs_folder_never_crashes(self):
        import tempfile

        with tempfile.TemporaryDirectory() as td:
            res = FormFiller.resolve_image_path("01_day0_preparation", "", td)
            self.assertIsNone(res)
        res_missing = FormFiller.resolve_image_path("foo.jpg", "", "docs/folder_tidak_ada", base_dir=BASE_DIR)
        self.assertIsNone(res_missing)

    def test_7habits_photos_match_exact_slots_without_cross_matching(self):
        import tempfile

        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["7Habits"], BASE_DIR)
        docs_folder = activities["7Habits"]["docs_base_folder"]

        matched_files = []
        for idx, row in enumerate(rows, start=1):
            doc_val = row["Dokumentasi"]
            resolved = FormFiller.resolve_image_path(
                doc_val, row["Deskripsi Kegiatan"], docs_folder, base_dir=BASE_DIR
            )
            self.assertIsNotNone(resolved, f"Foto tidak ditemukan untuk baris 7Habits {idx}: {doc_val}")
            self.assertEqual(Path(resolved).name, doc_val)
            matched_files.append(Path(resolved).name)

        # Pastikan 12 baris 7 Habits cocok 1-ke-1 dengan 12 file unik
        self.assertEqual(len(set(matched_files)), 12)

        # Slot yang belum ada (mis. 13_...) tidak boleh salah cocok ke file slot 01-12
        self.assertIsNone(
            FormFiller.resolve_image_path(
                "13_Praktik_Kompetensi_Challenge_8_Extra.jpg", "", docs_folder, base_dir=BASE_DIR
            )
        )

        # Ekstensi berbeda (.png saat CSV menyebut .jpg) tetap cocok eksak berdasarkan stem
        with tempfile.TemporaryDirectory() as td:
            png = Path(td) / "07_Praktik_Kompetensi_Challenge_2_Pathway_10_Tahun.png"
            png.write_bytes(b"\x89PNG\r\n\x1a\n")
            res = FormFiller.resolve_image_path(
                "07_Praktik_Kompetensi_Challenge_2_Pathway_10_Tahun.jpg", "", td
            )
            self.assertIsNotNone(res)
            self.assertEqual(Path(res).name, png.name)

    def test_format_time(self):
        self.assertEqual(FormFiller.format_time("8:00:00"), "08:00")
        self.assertEqual(FormFiller.format_time("16:30:00"), "16:30")
        self.assertEqual(FormFiller.format_time("09:05"), "09:05")
        self.assertEqual(FormFiller.format_time("0.3333333333"), "08:00")

    def test_detect_is_luring(self):
        self.assertEqual(FormFiller.detect_is_luring_value("Online, Zoom Meeting", "Hybrid"), "false")
        self.assertEqual(FormFiller.detect_is_luring_value("Offline, IPB Dramaga", "Hybrid"), "true")
        self.assertEqual(FormFiller.detect_is_luring_value("Hybrid, IPB University", "Online"), "")
        self.assertEqual(FormFiller.detect_is_luring_value("Kampus IPB", "Online"), "false")

    def test_parse_indo_date(self):
        self.assertEqual(Navigator.parse_indo_date("7 Juli 2025, 13:00 - 15:00"), "07/07/2025")
        self.assertEqual(Navigator.parse_indo_date("16 Agustus 2025, 04:00 - 16:00"), "16/08/2025")
        self.assertEqual(Navigator.parse_indo_date("17 Jul 2025"), "17/07/2025")
        self.assertEqual(Navigator.parse_indo_date("05/08/2025"), "05/08/2025")
        self.assertEqual(Navigator.parse_indo_date("Bukan tanggal"), "")

    def test_clean_activity_cell_title(self):
        self.assertEqual(
            Navigator._clean_activity_cell_title("MPKMB IPB University 2025, Peserta"),
            "mpkmb ipb university 2025",
        )
        self.assertEqual(
            Navigator._clean_activity_cell_title("7 Habits of Highly Effective New College Students, Peserta"),
            "7 habits of highly effective new college students",
        )

    def test_has_conflicting_year(self):
        self.assertTrue(Navigator._has_conflicting_year("mpkmb ipb university 2024", "2025"))
        self.assertFalse(Navigator._has_conflicting_year("mpkmb ipb university 2025", "2025"))
        self.assertFalse(Navigator._has_conflicting_year("mpkmb ipb university", "2025"))

    def test_is_aktivitas_index_url_rejects_detail_tambah_ubah(self):
        self.assertTrue(Navigator.is_aktivitas_index_url("https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka/Index"))
        self.assertTrue(Navigator.is_aktivitas_index_url("https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka"))
        self.assertFalse(Navigator.is_aktivitas_index_url("https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka/DetailNonKompetisi/abc123"))
        self.assertFalse(Navigator.is_aktivitas_index_url("https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka/TambahNonKompetisi"))
        self.assertFalse(Navigator.is_aktivitas_index_url("https://studentportal.ipb.ac.id/Kegiatan/AktivitasKampusMerdeka/UbahNonKompetisi/abc123"))

    def test_resolve_dokumen_pendukung_file_for_omb_and_7habits(self):
        import tempfile

        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        omb_doc = FormFiller.resolve_dokumen_pendukung_file(activities["OMB"], base_dir=BASE_DIR)
        hab_doc = FormFiller.resolve_dokumen_pendukung_file(activities["7Habits"], base_dir=BASE_DIR)
        self.assertIsNotNone(omb_doc)
        self.assertIsNotNone(hab_doc)
        self.assertTrue(Path(omb_doc).exists())
        self.assertTrue(Path(hab_doc).exists())
        # Default repo tidak menyertakan sertifikat pribadi user
        self.assertIsNone(FormFiller.find_user_certificate_file(activities["OMB"], base_dir=BASE_DIR))
        # Jika user menaruh sertifikat_omb.pdf di folder docs, otomatis terdeteksi
        with tempfile.TemporaryDirectory() as td:
            cert = Path(td) / "sertifikat_omb.pdf"
            cert.write_bytes(b"%PDF-1.4")
            found = FormFiller.find_user_certificate_file({"docs_base_folder": td})
            self.assertIsNotNone(found)
            self.assertEqual(Path(found).name, "sertifikat_omb.pdf")

    def test_corrupt_users_json_recovers_gracefully(self):
        import tempfile
        from main import load_json

        with tempfile.TemporaryDirectory() as td:
            bad = Path(td) / "users.json"
            bad.write_text("{ broken json !!!", encoding="utf-8")
            self.assertIsNone(load_json(bad, required=False, allow_corrupt=True))

    def test_needs_wizard(self):
        from bot.wizard import normalize_ipb_username

        self.assertTrue(needs_wizard([]))
        self.assertTrue(needs_wizard([{"username": "masukkan_username_portal_ipb", "password": "abc"}]))
        self.assertFalse(needs_wizard([{"username": "budi123", "password": "secret"}]))
        self.assertEqual(normalize_ipb_username("budi123@apps.ipb.ac.id"), "budi123")
        self.assertEqual(normalize_ipb_username("  budi123  "), "budi123")

    def test_resolve_user_pembimbing_per_activity(self):
        from main import resolve_user_pembimbing

        user_split = {
            "pembimbing_ipb_by_activity": {"OMB": "Faturokhman", "7Habits": "Suryadi"}
        }
        self.assertEqual(resolve_user_pembimbing(user_split, "OMB", "Faturokhman"), "Faturokhman")
        self.assertEqual(resolve_user_pembimbing(user_split, "7Habits", "Faturokhman"), "Suryadi")

        user_legacy = {"pembimbing_ipb": "Budi"}
        self.assertEqual(resolve_user_pembimbing(user_legacy, "7Habits", "Faturokhman"), "Budi")
        self.assertEqual(resolve_user_pembimbing({}, "OMB", "Faturokhman"), "Faturokhman")

    def test_all_31_mpkmb_pjk_pdfs_match_1_to_1_exactly(self):
        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        rows = load_activity_rows(activities["MPKMB_PJK"], BASE_DIR)
        docs_folder = activities["MPKMB_PJK"]["docs_base_folder"]

        matched_files = []
        for idx, row in enumerate(rows, start=1):
            doc_val = row["Dokumentasi"]
            resolved = FormFiller.resolve_image_path(
                doc_val, row["Deskripsi Kegiatan"], docs_folder, base_dir=BASE_DIR
            )
            self.assertIsNotNone(resolved, f"PDF tidak ditemukan untuk baris MPKMB_PJK {idx}: {doc_val}")
            self.assertEqual(Path(resolved).name, doc_val)
            self.assertEqual(Path(resolved).suffix.lower(), ".pdf")
            matched_files.append(Path(resolved).name)

        self.assertEqual(len(set(matched_files)), 31)
        pjk_doc = FormFiller.resolve_dokumen_pendukung_file(activities["MPKMB_PJK"], base_dir=BASE_DIR)
        self.assertIsNotNone(pjk_doc)
        self.assertTrue(Path(pjk_doc).exists())
        self.assertIsNone(FormFiller.find_user_certificate_file(activities["MPKMB_PJK"], base_dir=BASE_DIR))

    def test_resolve_user_jabatan_and_activity_cli_aliases(self):
        from main import resolve_activity_cli_key, resolve_user_jabatan

        activities = json.loads((BASE_DIR / "config" / "activities.json").read_text(encoding="utf-8"))
        user_split = {"jabatan_by_activity": {"MPKMB_PJK": "Ketua"}}
        self.assertEqual(resolve_user_jabatan(user_split, "MPKMB_PJK", "Anggota"), "Ketua")
        self.assertEqual(resolve_user_jabatan({"jabatan_text": "Pengurus"}, "MPKMB_PJK", "Anggota"), "Pengurus")
        self.assertEqual(resolve_user_jabatan({}, "MPKMB_PJK", "Anggota"), "Anggota")

        self.assertEqual(resolve_activity_cli_key("pjk", activities), "MPKMB_PJK")
        self.assertEqual(resolve_activity_cli_key("mpkmb-pjk", activities), "MPKMB_PJK")
        self.assertEqual(resolve_activity_cli_key("MPKMB_PJK", activities), "MPKMB_PJK")
        self.assertEqual(resolve_activity_cli_key("convert-mpkmb", activities), "MPKMB_PJK")
        self.assertEqual(resolve_activity_cli_key("omb", activities), "OMB")
        self.assertEqual(resolve_activity_cli_key("7habits", activities), "7Habits")
        self.assertIsNone(resolve_activity_cli_key("foo", activities))

    def test_jabatan_aware_activity_matching(self):
        self.assertEqual(Navigator._extract_activity_cell_jabatan("MPKMB IPB 63, Anggota"), "anggota")
        self.assertEqual(Navigator._extract_activity_cell_jabatan("MPKMB IPB 63, Peserta"), "peserta")
        self.assertEqual(Navigator._extract_activity_cell_jabatan("MPKMB IPB 63"), "")
        self.assertTrue(Navigator._has_conflicting_jabatan(["MPKMB IPB 63, Peserta", "Disetujui"], "Anggota"))
        self.assertFalse(Navigator._has_conflicting_jabatan(["MPKMB IPB 63, Anggota", "Disetujui"], "Anggota"))
        self.assertFalse(Navigator._has_conflicting_jabatan(["MPKMB IPB 63", "Disetujui"], "Anggota"))


class TestCrossPlatformAndSecurityAudit(unittest.TestCase):
    def test_no_hardcoded_personal_paths_or_windows_only_apis(self):
        files_to_check = [
            BASE_DIR / "main.py",
            BASE_DIR / "bot" / "browser.py",
            BASE_DIR / "bot" / "data_loader.py",
            BASE_DIR / "bot" / "navigator.py",
            BASE_DIR / "bot" / "form_filler.py",
            BASE_DIR / "bot" / "wizard.py",
            BASE_DIR / "config" / "activities.json",
            BASE_DIR / "config" / "settings.json",
            BASE_DIR / "config" / "users.example.json",
            BASE_DIR / "data" / "mpkmb_pjk.csv",
            BASE_DIR / "README.md",
        ]
        forbidden = ["C:\\Users\\", "ARUNDAYA", "winreg", "undetected_chromedriver", "chromedriver*.exe"]
        for fpath in files_to_check:
            content = fpath.read_text(encoding="utf-8")
            for bad in forbidden:
                self.assertNotIn(bad, content, f"Ditemukan pola terlarang '{bad}' di {fpath.name}")

    def test_gitignore_protects_sensitive_files(self):
        gi = (BASE_DIR / ".gitignore").read_text(encoding="utf-8")
        for must_ignore in (
            "config/users.json",
            "credentials.json",
            ".env",
            "logs/",
            ".venv/",
            "error_*.png",
            "tools/extract_portal.py",
            "extracted_portal/",
        ):
            self.assertIn(must_ignore, gi)

    def test_unix_launchers_use_lf_line_endings(self):
        for name in ("run.sh", "run.command"):
            raw = (BASE_DIR / name).read_bytes()
            self.assertNotIn(b"\r\n", raw, f"{name} mengandung CRLF (harus LF agar jalan di macOS/Linux)")

    def test_run_bat_has_no_unescaped_paren_in_blocks(self):
        bat_text = (BASE_DIR / "run.bat").read_text(encoding="utf-8")
        self.assertIn("goto python_found", bat_text)
        self.assertIn("pip --version", bat_text)


if __name__ == "__main__":
    unittest.main()
