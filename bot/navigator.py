"""
bot/navigator.py
────────────────
Navigasi halaman di Student Portal IPB University:
  - Login otomatis + fallback manual thread-safe (jika CAPTCHA/SSO)
  - Navigasi cepat ke halaman Aktivitas & form TambahNonKompetisi
  - Pencarian aktivitas akurat (mencegah duplikasi lintas format judul)
  - Pembuatan aktivitas otomatis cepat + fallback interaktif jika ditolak portal
  - Pengambilan entri logbook eksisting untuk skip otomatis
"""

import logging
import re
import threading
import time
from typing import Any, Optional

from colorama import Fore, Style  # type: ignore
from selenium.common.exceptions import NoSuchElementException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)

# Lock global agar prompt input() interaktif tidak bertabrakan saat multi-user paralel
INPUT_LOCK = threading.Lock()

PORTAL_BASE = "https://studentportal.ipb.ac.id"
LOGIN_URL = f"{PORTAL_BASE}/"
AKTIVITAS_URL = f"{PORTAL_BASE}/Kegiatan/AktivitasKampusMerdeka/Index"
TAMBAH_NON_KOMPETISI_URL = f"{PORTAL_BASE}/Kegiatan/AktivitasKampusMerdeka/TambahNonKompetisi"

INDO_MONTHS = {
    "januari": "01",
    "jan": "01",
    "februari": "02",
    "feb": "02",
    "maret": "03",
    "mar": "03",
    "april": "04",
    "apr": "04",
    "mei": "05",
    "juni": "06",
    "jun": "06",
    "juli": "07",
    "jul": "07",
    "agustus": "08",
    "agu": "08",
    "ags": "08",
    "september": "09",
    "sep": "09",
    "oktober": "10",
    "okt": "10",
    "november": "11",
    "nov": "11",
    "desember": "12",
    "des": "12",
}


class Navigator:
    """Navigasi halaman untuk satu instance BotBrowser."""

    def __init__(self, browser: Any, form_filler: Optional[Any] = None):
        self.browser = browser
        self.driver = browser.driver
        self.wait = browser.wait
        self.form_filler: Optional[Any] = form_filler
        self.display_name = browser.user_config.get(
            "display_name", browser.user_config.get("username", "?")
        )

    def _log(self, msg: str) -> None:
        log.info(f"[{self.display_name}] {msg}")

    def _warn(self, msg: str) -> None:
        log.warning(f"[{self.display_name}] {msg}")

    def _err(self, msg: str) -> None:
        log.error(f"[{self.display_name}] {msg}")

    def _wait_page_ready(self, timeout: int = 12) -> None:
        try:
            WebDriverWait(self.driver, timeout).until(
                lambda d: d.execute_script("return document.readyState") == "complete"
            )
        except TimeoutException:
            pass

    # ═══════════════════════════════════════════════════════════════════════
    #  LOGIN
    # ═══════════════════════════════════════════════════════════════════════

    def login(self) -> bool:
        """Login ke studentportal.ipb.ac.id dengan deteksi error cepat & fallback manual thread-safe."""
        username = self.browser.user_config["username"]
        password = self.browser.user_config["password"]

        self._log(f"Login ke {LOGIN_URL} ...")
        try:
            self.driver.get(LOGIN_URL)
            self._wait_page_ready()

            if self._is_logged_in():
                self._log("Sudah login!")
                return True

            u = self.wait.until(EC.visibility_of_element_located((By.ID, "Username")))
            u.clear()
            self.browser.human_type(u, username)

            p = self.driver.find_element(By.ID, "Password")
            p.clear()
            self.browser.human_type(p, password)

            self.driver.find_element(
                By.CSS_SELECTOR, "button[type='submit'], input[type='submit']"
            ).click()

            # Tunggu redirect keluar dari halaman login ATAU fail-fast jika muncul pesan error password salah
            deadline = time.monotonic() + 12.0
            login_err = ""
            while time.monotonic() < deadline:
                if self._is_logged_in():
                    self._wait_page_ready()
                    self._log("Login berhasil!")
                    return True
                login_err = self._read_login_error()
                if login_err:
                    self._warn(f"Login otomatis ditolak portal: {login_err}")
                    break
                time.sleep(0.3)

            return self._manual_login_prompt(username, reason=login_err)

        except TimeoutException:
            self._warn("Timeout saat menunggu form login")
            return self._manual_login_prompt(username, reason="Halaman login lambat dimuat")
        except WebDriverException as e:
            msg = str(e.msg if hasattr(e, "msg") else e)
            if any(k in msg for k in ("ERR_NAME_NOT_RESOLVED", "ERR_INTERNET_DISCONNECTED", "ERR_CONNECTION")):
                self._err(
                    "Tidak bisa membuka studentportal.ipb.ac.id — cek koneksi internet kamu atau status server portal IPB."
                )
                return False
            raise

    def _read_login_error(self) -> str:
        """Deteksi pesan error di halaman login (misal username/password salah) secara instan."""
        try:
            err = self.driver.execute_script(
                """
                const sels = '.alert-danger, .validation-summary-errors, .swal2-html-container, .field-validation-error';
                for (const el of document.querySelectorAll(sels)) {
                    if (el.offsetParent !== null) {
                        const t = (el.innerText || '').trim();
                        if (t) return t;
                    }
                }
                return '';
                """
            )
            return str(err or "").strip()
        except Exception:
            return ""

    def _is_logged_in(self) -> bool:
        current = (self.driver.current_url or "").lower()
        if "studentportal.ipb.ac.id" not in current:
            return False
        if "login" in current or "account/login" in current:
            return False
        # Pastikan form login tidak lagi tampil
        try:
            u_els = self.driver.find_elements(By.ID, "Username")
            if u_els and u_els[0].is_displayed():
                return False
        except Exception:
            pass
        return True

    def _manual_login_prompt(self, username: str, reason: str = "") -> bool:
        """Minta user login manual (aman untuk multi-thread)."""
        detail = f"\n>>> Pesan portal: {reason}" if reason else ""
        with INPUT_LOCK:
            print(
                f"\n{Fore.YELLOW}>>> [{self.display_name}] Login otomatis gagal (password salah / CAPTCHA / SSO?)."
                f"{detail}"
                f"\n>>> Silakan login MANUAL di jendela Chrome untuk akun '{username}'."
                f"\n>>> Setelah dashboard terbuka, tekan ENTER di sini"
                f"\n>>> (Tip: lain kali bisa pilih opsi [3] di menu awal untuk ubah password tersimpan)...{Style.RESET_ALL}\n"
            )
            try:
                input()
            except EOFError:
                return False
        if self._is_logged_in():
            self._log("Login manual berhasil!")
            return True
        self._err("Login tetap gagal setelah login manual")
        return False

    # ═══════════════════════════════════════════════════════════════════════
    #  NAVIGASI KE HALAMAN AKTIVITAS
    # ═══════════════════════════════════════════════════════════════════════

    def go_to_aktivitas_page(self) -> bool:
        """Navigasi cepat ke halaman daftar Aktivitas Kampus Merdeka."""
        self._log("Membuka halaman Aktivitas...")
        try:
            self.driver.get(AKTIVITAS_URL)
            self._wait_page_ready()
            if self._is_on_aktivitas_page():
                # Tunggu tabel muncul jika ada (max 5 detik)
                try:
                    WebDriverWait(self.driver, 5).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, "table, .table, a[href*='TambahNonKompetisi']"))
                    )
                except TimeoutException:
                    pass
                return True
        except Exception as e:
            self._warn(f"Gagal buka URL Aktivitas langsung: {type(e).__name__}: {e}")

        return self._navigate_via_navbar()

    def _is_on_aktivitas_page(self) -> bool:
        """
        True HANYA jika sedang di halaman daftar AktivitasKampusMerdeka/Index
        (BUKAN di TambahNonKompetisi, DetailNonKompetisi, atau UbahNonKompetisi!).
        """
        return self.is_aktivitas_index_url(self.driver.current_url or "")

    @staticmethod
    def is_aktivitas_index_url(url: str) -> bool:
        current = (url or "").strip().lower().split("?", 1)[0].rstrip("/")
        if "aktivitaskampusmerdeka" not in current:
            return False
        if any(seg in current for seg in ("tambah", "detail", "ubah", "edit", "delete")):
            return False
        return current.endswith("/aktivitaskampusmerdeka") or current.endswith("/aktivitaskampusmerdeka/index")

    def _navigate_via_navbar(self) -> bool:
        """Fallback navigasi via sidebar Kemahasiswaan > Aktivitas."""
        try:
            for sel in [
                "//a[contains(.,'Kemahasiswaan')]",
                "//li[contains(@class,'treeview')]//a[contains(.,'Kemahasiswaan')]",
            ]:
                els = self.driver.find_elements(By.XPATH, sel)
                if els:
                    self.driver.execute_script("arguments[0].click();", els[0])
                    self.browser.short_pause()
                    break

            for sel in [
                "//a[contains(@href,'AktivitasKampusMerdeka')]",
                "//a[contains(text(),'Aktivitas')]",
            ]:
                try:
                    el = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, sel)))
                    self.driver.execute_script("arguments[0].click();", el)
                    self._wait_page_ready()
                    if self._is_on_aktivitas_page():
                        return True
                except TimeoutException:
                    continue

            self._err("Menu Aktivitas tidak ditemukan di navbar")
            return False
        except Exception as e:
            self._err(f"Gagal navigasi via navbar: {e}")
            return False

    # ═══════════════════════════════════════════════════════════════════════
    #  CARI ATAU BUAT AKTIVITAS
    # ═══════════════════════════════════════════════════════════════════════

    def find_or_create_activity(
        self,
        activity_config: dict[str, Any],
        run_mode: str = "live",
        cert_mode: str = "manual",
    ) -> Optional[str]:
        """
        Cari aktivitas di tabel halaman Aktivitas.
        - Jika sudah ada → langsung kembalikan URL logbook-nya.
        - Jika belum ada → buat otomatis cepat → kembalikan URL logbook-nya.
        """
        nama = activity_config["nama_kegiatan"]
        alternatif = activity_config.get("nama_kegiatan_alternatif", [])
        all_names = [nama] + alternatif

        self._log(f"Mencari aktivitas: '{nama}' ...")

        if not self._is_on_aktivitas_page():
            if not self.go_to_aktivitas_page():
                return None

        logbook_url = self._search_activity_in_table(
            all_names, expected_jabatan=activity_config.get("jabatan_text")
        )
        if logbook_url:
            self._log(f"Aktivitas sudah ada! URL logbook: {logbook_url}")
            return logbook_url

        self._log(f"Aktivitas '{nama}' belum ada. Membuat baru secara otomatis...")
        return self._create_new_activity(activity_config, run_mode, cert_mode=cert_mode)

    def _expand_datatable_if_present(self) -> None:
        """Jika tabel memakai pagination DataTables, tampilkan sebanyak mungkin baris."""
        try:
            self.driver.execute_script(
                """
                const sel = document.querySelector("select[name*='_length']");
                if (sel && sel.options.length > 0) {
                    let bestVal = sel.options[sel.options.length - 1].value;
                    for (const o of sel.options) {
                        if (o.value === '-1' || o.value === '100') { bestVal = o.value; break; }
                    }
                    if (sel.value !== bestVal) {
                        sel.value = bestVal;
                        sel.dispatchEvent(new Event('change', {bubbles: true}));
                    }
                }
                """
            )
            self.browser.short_pause()
        except Exception:
            pass

    @staticmethod
    def _clean_activity_cell_title(cell_text: str) -> str:
        """
        Bersihkan suffix jabatan yang otomatis ditambahkan portal di kolom judul,
        misal 'MPKMB IPB University 2025, Peserta' -> 'mpkmb ipb university 2025'.
        """
        cleaned = re.sub(
            r",\s*(peserta|anggota|ketua|wakil ketua|pengurus|panitia|sekretaris|bendahara)\s*$",
            "",
            cell_text.strip(),
            flags=re.IGNORECASE,
        )
        return re.sub(r"\s+", " ", cleaned).strip().lower()

    @staticmethod
    def _extract_activity_cell_jabatan(cell_text: str) -> str:
        """Ekstrak suffix jabatan dari sel judul portal (mis. '..., Peserta' -> 'peserta')."""
        m = re.search(
            r",\s*(peserta|anggota|ketua|wakil ketua|pengurus|panitia|sekretaris|bendahara)\s*$",
            cell_text.strip(),
            flags=re.IGNORECASE,
        )
        return m.group(1).strip().lower() if m else ""

    @staticmethod
    def _has_conflicting_jabatan(cell_texts: list[str], expected_jabatan: Optional[str]) -> bool:
        """True jika baris secara eksplisit menyebut jabatan yang BERBEDA dari expected_jabatan."""
        target = (expected_jabatan or "").strip().lower()
        if not target:
            return False
        found = {Navigator._extract_activity_cell_jabatan(t) for t in cell_texts}
        found.discard("")
        return bool(found) and target not in found

    @staticmethod
    def _has_conflicting_year(row_text: str, target_year: Optional[str]) -> bool:
        """True jika baris secara eksplisit hanya menyebut tahun yang BERBEDA dari target_year."""
        if not target_year:
            return False
        years_found = set(re.findall(r"\b(20\d{2})\b", row_text))
        return bool(years_found) and target_year not in years_found

    def _search_activity_in_table(
        self, names: list[str], expected_jabatan: Optional[str] = None
    ) -> Optional[str]:
        """
        Cari aktivitas di tabel halaman Aktivitas dengan prioritas cerdas:
          - Mendahulukan baris yang tidak berstatus 'Ditolak'
          - Mengabaikan baris yang jabatannya bertentangan dengan expected_jabatan (mis. Peserta vs Anggota)
          - Tahap 1: Exact match judul + tahun cocok di baris
          - Tahap 2: Partial match judul + tahun cocok di baris
          - Tahap 3: Fallback judul kuat tanpa tahun bentrok (jika user menaruh di semester lain)
        """
        try:
            self._expand_datatable_if_present()
            rows = self.driver.find_elements(By.CSS_SELECTOR, "table tbody tr, .table tbody tr")
            if not rows:
                return None

            target_year = None
            for name in names:
                m = re.search(r"\b(20\d{2})\b", name)
                if m:
                    target_year = m.group(1)
                    break

            row_records = []
            for row in rows:
                cells = row.find_elements(By.TAG_NAME, "td")
                if not cells:
                    continue
                cell_texts = [c.text.strip() for c in cells]
                if self._has_conflicting_jabatan(cell_texts, expected_jabatan):
                    continue
                row_full_lower = " ".join(cell_texts).lower()
                cleaned_cells = [self._clean_activity_cell_title(t) for t in cell_texts]
                is_rejected = "ditolak" in row_full_lower
                row_records.append((is_rejected, row, row_full_lower, cleaned_cells))

            # Urutkan agar baris yang tidak ditolak selalu dicek lebih dulu
            row_records.sort(key=lambda r: r[0])

            # Tahap 1: Exact match terhadap judul yang sudah dibersihkan (+ tahun cocok)
            for name in names:
                name_clean = re.sub(r"\s+", " ", name).strip().lower()
                for _, row, row_full_lower, cleaned_cells in row_records:
                    if target_year and target_year not in row_full_lower:
                        continue
                    if any(c == name_clean for c in cleaned_cells):
                        url = self._get_logbook_link_from_row(row)
                        if url:
                            return url

            # Tahap 2: Partial match (+ tahun cocok di baris)
            for name in names:
                name_clean = re.sub(r"\s+", " ", name).strip().lower()
                name_no_year = re.sub(r"\b20\d{2}\b", "", name_clean).strip()
                candidates = [name_clean] + ([name_no_year] if name_no_year and len(name_no_year) >= 6 else [])

                for cand in candidates:
                    for _, row, row_full_lower, cleaned_cells in row_records:
                        if target_year and target_year not in row_full_lower:
                            continue
                        if any(cand in c for c in cleaned_cells):
                            url = self._get_logbook_link_from_row(row)
                            if url:
                                return url

            # Tahap 3: Fallback judul jelas (tanpa tahun eksplisit yang bertentangan)
            for name in names:
                name_no_year = re.sub(r"\b20\d{2}\b", "", re.sub(r"\s+", " ", name).strip().lower()).strip()
                if len(name_no_year) < 5:
                    continue
                for _, row, row_full_lower, cleaned_cells in row_records:
                    if self._has_conflicting_year(" ".join(cleaned_cells), target_year):
                        continue
                    if any(name_no_year in c for c in cleaned_cells):
                        url = self._get_logbook_link_from_row(row)
                        if url:
                            return url

            return None
        except Exception as e:
            log.debug(f"[{self.display_name}] Pencarian tabel error: {e}")
            return None

    def _get_logbook_link_from_row(self, row) -> Optional[str]:
        """Ekstrak URL logbook langsung dari baris tabel."""
        links = row.find_elements(By.TAG_NAME, "a")
        for link in links:
            href = link.get_attribute("href") or ""
            title = (link.get_attribute("title") or "").lower()
            text = (link.text or "").lower()
            if (
                "logaktivitas" in href.lower()
                or "logbook" in href.lower()
                or title == "log"
                or "logbook" in text
            ):
                if href and not href.lower().startswith("javascript"):
                    return href

        # Fallback: buka halaman detail jika link logbook tidak muncul langsung
        for link in links:
            href = link.get_attribute("href") or ""
            if "detailnonkompetisi" in href.lower():
                return self._get_logbook_url_from_detail(href)
        return None

    def _get_logbook_url_from_detail(self, detail_url: str) -> Optional[str]:
        """Buka halaman detail aktivitas untuk mencari link logbook."""
        try:
            original_url = self.driver.current_url
            self.driver.get(detail_url)
            self._wait_page_ready()

            for link in self.driver.find_elements(By.TAG_NAME, "a"):
                href = link.get_attribute("href") or ""
                if "logaktivitas" in href.lower() or "logbook" in href.lower():
                    self.driver.get(original_url)
                    self._wait_page_ready()
                    return href

            if self._is_on_logbook_page():
                return self.driver.current_url

            self.driver.get(original_url)
            self._wait_page_ready()
            return None
        except Exception as e:
            self._warn(f"Gagal cek halaman detail: {e}")
            return None

    def _is_on_logbook_page(self) -> bool:
        current = (self.driver.current_url or "").lower()
        return "logaktivitas" in current or "logbook" in current

    def _create_new_activity(
        self,
        activity_config: dict[str, Any],
        run_mode: str = "live",
        cert_mode: str = "manual",
    ) -> Optional[str]:
        """
        Buka langsung halaman TambahNonKompetisi (< 2 detik), isi seluruh field cepat,
        pause untuk upload sertifikat (jika mode manual & belum ada file),
        validasi & submit, lalu lanjut ke halaman Logbook.
        """
        if not self.form_filler:
            self._err("FormFiller belum diset — tidak bisa buat aktivitas baru")
            return None

        t0 = time.monotonic()
        try:
            # Langsung navigasi ke URL form (hemat 40+ detik dibanding polling XPath)
            self.driver.get(TAMBAH_NON_KOMPETISI_URL)
            self._wait_page_ready()

            try:
                self.wait.until(EC.presence_of_element_located((By.ID, "Judul")))
            except TimeoutException:
                self._err("Halaman form Tambah Aktivitas gagal dimuat (#Judul tidak ditemukan)")
                return None

            # Isi seluruh field form aktivitas
            if not self.form_filler.fill_activity_form(activity_config, cert_mode=cert_mode):
                self._warn("Ada kendala saat mengisi sebagian field form aktivitas")

            if run_mode != "live":
                self._log(
                    f"[DRY RUN] Form aktivitas terisi dalam {time.monotonic() - t0:.1f} detik (tidak di-submit)."
                )
                return None

            # Jika mode manual sertifikat & file belum terisi, pause agar user pilih sertifikat di Chrome
            already_submitted_by_user = False
            if cert_mode != "auto" and not self.form_filler.has_cert_file_selected():
                action = self._manual_cert_upload_prompt(activity_config)
                if action == "skip":
                    self._warn(f"Aktivitas '{activity_config['nama_kegiatan']}' dilewati oleh pengguna")
                    return None
                if action == "already_saved":
                    already_submitted_by_user = True

            if not already_submitted_by_user:
                # Submit dan cek hasil secara nyata
                ok_submit, err_msg = self.form_filler.submit_activity_form(run_mode="live")

                if not ok_submit:
                    self._warn(f"Portal menolak simpan aktivitas otomatis: {err_msg}")
                    if not self._manual_activity_recovery_prompt(activity_config["nama_kegiatan"], err_msg):
                        return None

            self._wait_page_ready()
            elapsed = time.monotonic() - t0
            current_url = self.driver.current_url

            if self._is_on_logbook_page():
                self._log(f"Aktivitas berhasil dibuat dalam {elapsed:.1f} detik! URL logbook: {current_url}")
                return current_url

            # Cari link logbook dari halaman Detail jika redirect ke DetailNonKompetisi
            if "detailnonkompetisi" in current_url.lower():
                for link in self.driver.find_elements(By.TAG_NAME, "a"):
                    href = link.get_attribute("href") or ""
                    if "logaktivitas" in href.lower():
                        self._log(f"Aktivitas dibuat ({elapsed:.1f}s)! URL logbook: {href}")
                        return href

            # Selalu buka ulang halaman daftar Aktivitas (Index) agar tabel terbaru termuat
            if not self.go_to_aktivitas_page():
                return None

            nama = activity_config["nama_kegiatan"]
            alternatif = activity_config.get("nama_kegiatan_alternatif", [])
            logbook_url = self._search_activity_in_table(
                [nama] + alternatif, expected_jabatan=activity_config.get("jabatan_text")
            )
            if logbook_url:
                self._log(f"Aktivitas baru ditemukan di tabel ({elapsed:.1f}s)! URL logbook: {logbook_url}")
            else:
                self._err(f"Aktivitas '{nama}' belum muncul di tabel Aktivitas setelah simpan")
            return logbook_url

        except Exception as e:
            self._err(f"Gagal buat aktivitas baru: {type(e).__name__}: {e}")
            return None

    def _manual_cert_upload_prompt(self, activity_config: dict[str, Any]) -> str:
        """
        Pause interaktif agar user bisa memilih file Sertifikat sendiri di Chrome
        sebelum bot menekan 'Simpan Draft' dan lanjut mengisi seluruh logbook.
        Returns: 'ready' | 'already_saved' | 'skip'
        """
        filler = self.form_filler
        if filler is None:
            return "skip"
        act_name = activity_config.get("nama_kegiatan", "Aktivitas")
        with INPUT_LOCK:
            while True:
                # Fokuskan ulang kotak File di Chrome jika masih di halaman TambahNonKompetisi
                if "tambahnonkompetisi" in (self.driver.current_url or "").lower():
                    filler.highlight_cert_input()

                print(
                    f"\n{Fore.YELLOW}{'=' * 66}"
                    f"\n  [UPLOAD SERTIFIKAT] {act_name}"
                    f"\n{'=' * 66}{Style.RESET_ALL}"
                    f"\n  Semua field aktivitas sudah diisi otomatis oleh bot!"
                    f"\n  Sekarang tinggal 1 langkah di jendela Chrome:"
                    f"\n    1. Klik tombol 'Choose File' di kotak yang disorot kuning"
                    f"\n       lalu pilih file Sertifikat kamu (.pdf / .jpg / .png)."
                    f"\n    2. Setelah file terpilih, kembali ke sini dan tekan ENTER"
                    f"\n       (biar bot yang klik 'Simpan Draft' dan langsung isi semua logbook!)."
                    f"\n       * Kalau telanjur klik 'Simpan Draft' sendiri juga aman, tinggal ENTER."
                    f"\n       * Belum punya file sertifikatnya? Ketik 'auto' lalu ENTER untuk"
                    f"\n         memakai foto dokumentasi sementara (bisa diganti nanti lewat 'Ubah')."
                    f"\n       * Ketik 'skip' lalu ENTER untuk melewati aktivitas ini."
                    f"\n{Fore.CYAN}  Tekan ENTER setelah selesai pilih file sertifikat (atau ketik auto/skip): {Style.RESET_ALL}",
                    end="",
                )
                try:
                    ans = input().strip().lower()
                except EOFError:
                    # Non-interactive fallback: pakai foto sementara agar tidak gagal
                    filler.attach_fallback_dokumen_pendukung(activity_config)
                    return "ready"

                if ans == "skip":
                    return "skip"

                # Cek apakah user sudah terlanjur klik Simpan Draft dan halaman sudah pindah!
                if "tambahnonkompetisi" not in (self.driver.current_url or "").lower():
                    self._log("Terdeteksi form sudah tersimpan oleh pengguna — langsung lanjut ke Logbook!")
                    return "already_saved"

                if ans == "auto":
                    if filler.attach_fallback_dokumen_pendukung(activity_config):
                        self._log("Foto dokumentasi sementara dilampirkan — lanjut Simpan Draft & isi Logbook!")
                        return "ready"
                    print(f"{Fore.RED}  [!] Gagal melampirkan foto sementara. Silakan pilih file manual di Chrome.{Style.RESET_ALL}")
                    continue

                if filler.has_cert_file_selected():
                    self._log("File sertifikat terdeteksi! Lanjut Simpan Draft & isi semua Logbook...")
                    return "ready"

                print(
                    f"{Fore.YELLOW}  [!] File sertifikat belum terlihat dipilih di Chrome."
                    f"\n      Pilih file dulu di kotak kuning Chrome lalu tekan ENTER,"
                    f"\n      atau ketik 'auto' + ENTER jika ingin pakai foto dokumentasi sementara.{Style.RESET_ALL}"
                )

    def _manual_activity_recovery_prompt(self, activity_name: str, error_detail: str) -> bool:
        """
        Fallback interaktif: jika portal tetap menolak simpan form aktivitas,
        tampilkan alasan error pastinya dan beri user kesempatan melengkapi & klik Simpan Draft di Chrome.
        """
        with INPUT_LOCK:
            print(
                f"\n{Fore.YELLOW}{'─' * 65}"
                f"\n>>> [{self.display_name}] Form Tambah Aktivitas '{activity_name}' perlu dicek:"
                f"\n>>> Alasan dari portal: {error_detail or 'Ada field wajib yang belum valid'}"
                f"\n>>> Silakan lengkapi field yang bertanda merah di jendela Chrome,"
                f"\n>>> lalu klik tombol 'Simpan Draft'."
                f"\n>>> Setelah tersimpan, tekan ENTER di sini agar bot lanjut isi logbook"
                f"\n>>> (atau ketik 'skip' lalu ENTER untuk melewati aktivitas ini):{Style.RESET_ALL} ",
                end="",
            )
            try:
                ans = input().strip().lower()
            except EOFError:
                return False
            print(f"{Fore.YELLOW}{'─' * 65}{Style.RESET_ALL}\n")
        return ans != "skip"

    # ═══════════════════════════════════════════════════════════════════════
    #  NAVIGASI KE LOGBOOK & CEK DUPLIKAT
    # ═══════════════════════════════════════════════════════════════════════

    def go_to_logbook(self, logbook_url: str) -> bool:
        """Buka halaman logbook langsung via URL."""
        try:
            self.driver.get(logbook_url)
            self._wait_page_ready()
            try:
                WebDriverWait(self.driver, 8).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "table, .table, a.btn-tool"))
                )
            except TimeoutException:
                pass
            self._log("Halaman logbook terbuka")
            return True
        except Exception as e:
            self._err(f"Gagal buka logbook: {e}")
            return False

    def get_existing_logbook_dates(self) -> set[str]:
        """
        Ambil key entri logbook yang sudah terisi di portal:
          - 'DD/MM/YYYY_HH:MM' (presisi tanggal + jam mulai)
          - 'DD/MM/YYYY' (fallback tanggal saja)
        """
        existing: set[str] = set()
        try:
            rows = self.driver.find_elements(By.CSS_SELECTOR, "table tbody tr, .table tbody tr")
            parsed_count = 0
            for row in rows:
                cells = row.find_elements(By.TAG_NAME, "td")
                for col_idx in (0, 1, 2):
                    if len(cells) <= col_idx:
                        continue
                    waktu_text = cells[col_idx].text.strip()
                    parsed_date = self.parse_indo_date(waktu_text)
                    if not parsed_date:
                        continue
                    parsed_count += 1
                    existing.add(parsed_date)
                    time_match = re.search(r"(\d{1,2})[:.](\d{2})", waktu_text)
                    if time_match:
                        h = int(time_match.group(1))
                        m = int(time_match.group(2))
                        existing.add(f"{parsed_date}_{h:02d}:{m:02d}")
                    break
            self._log(f"Terdeteksi {parsed_count} entri logbook sudah terisi di portal")
        except Exception as e:
            self._warn(f"Gagal mengambil daftar entri eksisting: {e}")
        return existing

    @staticmethod
    def parse_indo_date(date_str: str) -> str:
        """
        Konversi tanggal bahasa Indonesia ('7 Juli 2025, 13:00 - 15:00' atau '07 Jul 2025')
        menjadi 'DD/MM/YYYY'.
        """
        if not date_str:
            return ""
        text = date_str.split(",")[0].strip()
        match = re.search(r"\b(\d{1,2})\s+([A-Za-z]+)\s+(20\d{2})\b", text)
        if not match:
            # Cek format DD/MM/YYYY langsung
            slash = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", text)
            if slash:
                return f"{int(slash.group(1)):02d}/{int(slash.group(2)):02d}/{slash.group(3)}"
            return ""
        day, month_name, year = match.group(1), match.group(2).lower(), match.group(3)
        m_num = INDO_MONTHS.get(month_name)
        if not m_num:
            return ""
        return f"{int(day):02d}/{m_num}/{year}"
