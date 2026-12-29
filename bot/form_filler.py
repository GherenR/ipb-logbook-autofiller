"""
bot/form_filler.py
──────────────────
Mengisi form di Student Portal IPB University dengan cepat, terverifikasi, dan lintas OS:
  1. Form Tambah Aktivitas Non-Kompetisi (#main_form)
  2. Modal Tambah Logbook Entry
"""

import logging
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)

# Pemetaan Soft Skills Inggris -> Indonesia sesuai opsi resmi AJAX portal IPB
SOFT_SKILLS_MAP = {
    "adapt": "Kemampuan adaptasi",
    "lead": "Kepemimpinan",
    "collab": "Kerjasama",
    "critic": "Berpikir kritis",
    "creat": "Kreativitas dan inovasi",
    "innov": "Kreativitas dan inovasi",
    "problem": "Pengambilan keputusan",
    "complex": "Pengambilan keputusan",
    "decision": "Pengambilan keputusan",
    "curio": "Keingintahuan",
    "learn": "Keingintahuan",
    "resil": "Ketangguhan dan fleksibilitas",
    "flexib": "Ketangguhan dan fleksibilitas",
    "commun": "Komunikasi",
    "system": "Pemikiran sistem",
    "emot": "Kecerdasan emosional",
}

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".webp", ".pdf")


class FormFiller:
    """Pengisi form portal IPB berbasis verified DOM/jQuery API + smart explicit waits."""

    def __init__(self, browser, base_dir: Optional[Path] = None):
        self.browser = browser
        self.driver = browser.driver
        self.wait = browser.wait
        self.base_dir = base_dir or Path(__file__).resolve().parent.parent

    # ═══════════════════════════════════════════════════════════════════════
    #  1. FORM AKTIVITAS (TambahNonKompetisi — #main_form)
    # ═══════════════════════════════════════════════════════════════════════

    def fill_activity_form(self, activity_config: dict[str, Any], cert_mode: str = "manual") -> bool:
        """
        Isi seluruh field pada form TambahNonKompetisi dengan cepat (~2 detik)
        menggunakan jQuery/Select2 API terverifikasi + dynamic AJAX waits.
        cert_mode:
          - 'manual': upload otomatis HANYA jika user menaruh file sertifikat*.pdf/.jpg/.png di docs/;
                      jika tidak, sorot kolom File agar user memilih sertifikat sendiri di Chrome.
          - 'auto'  : otomatis melampirkan foto dokumentasi sementara jika belum ada file sertifikat.
        """
        log.info(f"[Form] Mengisi form aktivitas: {activity_config.get('nama_kegiatan')}")
        try:
            # 1. Tahun Semester (wajib)
            self._set_select2_value("TahunSemesterId", activity_config.get("tahun_semester_text", ""))

            # 2. Kelompok Kegiatan (wajib — memicu AJAX pemuatan ListSoftSkillId)
            self._set_select2_value(
                "KategoriAktivitasKampusMerdekaId",
                activity_config.get("kelompok_kegiatan_text", "Pelatihan"),
            )

            # Isi field independen sambil menunggu AJAX ListSoftSkillId selesai di latar belakang!
            # 3. Nama Kegiatan (wajib)
            self._set_input_verified("Judul", activity_config.get("nama_kegiatan", ""))

            # 4. Deskripsi Kegiatan (wajib)
            self._set_input_verified("Deskripsi", activity_config.get("deskripsi", ""))

            # 5. Penyelenggara (wajib)
            self._set_input_verified("Penyelenggara", activity_config.get("penyelenggara", ""))

            # 6. Skala Kegiatan (wajib)
            self._set_select2_value(
                "LevelAktivitasKampusMerdekaId",
                activity_config.get("skala_kegiatan_text", "IPB"),
            )

            # 7. Tanggal Mulai (wajib) & Tanggal Selesai
            self._set_datepicker_verified("Tmt", activity_config.get("tanggal_mulai", ""))
            self._set_datepicker_verified("Tst", activity_config.get("tanggal_selesai", ""))

            # 8. Negara (wajib — saat Indonesia/98, langsung menampilkan .IndonesiaGroup tanpa AJAX!)
            self._set_select2_value("NegaraId", activity_config.get("negara_text", "Indonesia"))
            self.browser.short_pause()

            # 9. Kota/Kabupaten (semua 641 opsi sudah ada di DOM -> set instan!)
            kota = activity_config.get("kota", "")
            if kota:
                if not self._set_select2_value("KotaKabupatenId", kota):
                    self._set_select2_ajax_search("KotaKabupatenId", kota)

            # 10. Lokasi Kegiatan
            self._set_input_verified("Lokasi", activity_config.get("lokasi", ""), required=False)

            # 11. Tipe Penyelenggaraan (radio name="IsLuring")
            tipe_val = self.detect_is_luring_value("", activity_config.get("tipe_penyelenggaraan", "Hybrid"))
            self._set_radio_by_name_value("IsLuring", tipe_val)

            # 12. Jenis Kepesertaan (wajib — radio name="IsKelompok": false=Individu, true=Kelompok)
            kepesertaan = str(activity_config.get("kepesertaan", "Individu")).strip().lower()
            kelompok_val = "true" if "kelompok" in kepesertaan else "false"
            self._set_radio_by_name_value("IsKelompok", kelompok_val)

            # 13. Jabatan Saya (wajib)
            self._set_select2_value(
                "JabatanKeikutSertaanKegiatanId",
                activity_config.get("jabatan_text", "Peserta"),
            )

            # 14. Jumlah Peserta (wajib)
            jumlah = str(activity_config.get("jumlah_peserta", "") or "").strip()
            if jumlah:
                self._set_input_verified("JumlahPeserta", jumlah)

            # 15. Dokumen Pendukung — Nama, File (WAJIB 'harus'!), & Link
            doc_nama = activity_config.get("dokumen_pendukung_nama", "Sertifikat Kegiatan")
            doc_link = activity_config.get("dokumen_pendukung_link", "https://ipb.ac.id")
            self._set_input_verified("ListDokumenPendukung_0__Nama", doc_nama)
            if doc_link:
                self._set_input_verified("ListDokumenPendukung_0__Link", doc_link, required=False)

            user_cert = self.find_user_certificate_file(activity_config, base_dir=self.base_dir)
            if user_cert:
                self._upload_file("ListDokumenPendukung_0__File", user_cert)
                log.info(f"    [OK] Sertifikat pribadi ditemukan & diupload otomatis: {Path(user_cert).name}")
            elif cert_mode == "auto":
                fallback_doc = self.resolve_dokumen_pendukung_file(activity_config, base_dir=self.base_dir)
                if fallback_doc:
                    self._upload_file("ListDokumenPendukung_0__File", fallback_doc)
                    log.info(
                        "    [i] Mode auto: Dokumen Pendukung (Draft) diisi foto dokumentasi sementara "
                        "(bisa diganti sertifikat pribadi lewat tombol 'Ubah' sebelum Finalisasi)"
                    )
            else:
                log.info("    [i] Mode manual sertifikat: menunggu user memilih file sertifikat di Chrome")

            # 16. Soft Skills (wajib — tunggu AJAX Kategori selesai lalu pilih semua yang cocok!)
            soft = activity_config.get("soft_skills", "")
            if soft:
                self._set_soft_skills("ListSoftSkillId", soft)

            # 17. Pembimbing IPB (wajib — AJAX ChosenPegawai /AjaxCombobox/Pegawai)
            pembimbing = str(activity_config.get("pembimbing_ipb", "") or "").strip()
            if pembimbing:
                ok_dosen = self._set_pembimbing_ipb("ListDosenPembimbingId", pembimbing)
                if not ok_dosen:
                    log.warning(f"    [!] Pembimbing IPB '{pembimbing}' belum terpilih otomatis")

            # Jika mode manual sertifikat & belum ada file terpilih, scroll & sorot kotak File di Chrome
            if cert_mode != "auto" and not self.has_cert_file_selected():
                self.highlight_cert_input()

            log.info("[Form] Pengisian field form aktivitas selesai")
            return True

        except Exception as e:
            log.error(f"[Form] Error mengisi form aktivitas: {type(e).__name__}: {e}")
            self._screenshot("error_activity_form")
            return False

    def has_cert_file_selected(self) -> bool:
        """Cek apakah input #ListDokumenPendukung_0__File sudah berisi file yang dipilih."""
        try:
            val = self.driver.execute_script(
                "const el = document.getElementById('ListDokumenPendukung_0__File'); return el ? (el.value || '') : '';"
            )
            return bool(str(val).strip())
        except Exception:
            return False

    def highlight_cert_input(self) -> None:
        """Scroll ke bagian Dokumen Pendukung dan sorot kotak upload File agar langsung terlihat user."""
        try:
            self.driver.execute_script(
                """
                const el = document.getElementById('ListDokumenPendukung_0__File');
                if (!el) return;
                el.scrollIntoView({ behavior: 'smooth', block: 'center' });
                const box = el.closest('.form-group') || el;
                box.style.outline = '3px solid #f59e0b';
                box.style.backgroundColor = '#fef3c7';
                box.style.padding = '8px';
                box.style.borderRadius = '6px';
                """
            )
        except Exception:
            pass

    def attach_fallback_dokumen_pendukung(self, activity_config: dict[str, Any]) -> bool:
        """Lampirkan foto dokumentasi sementara saat user mengetik 'auto' di prompt upload sertifikat."""
        fallback_doc = self.resolve_dokumen_pendukung_file(activity_config, base_dir=self.base_dir)
        if not fallback_doc:
            return False
        self._upload_file("ListDokumenPendukung_0__File", fallback_doc)
        return self.has_cert_file_selected()

    def submit_activity_form(self, run_mode: str = "live") -> tuple[bool, str]:
        """
        Validasi dan submit #main_form ('Simpan Draft'), lalu verifikasi hasil secara nyata.
        Returns: (success: bool, message: str)
        """
        if run_mode != "live":
            log.info("[Form] [DRY RUN] Form aktivitas tidak di-submit")
            return True, "DRY RUN"

        try:
            # Cek validasi sisi klien jQuery Validate sebelum klik submit
            client_errors = self._collect_client_validation_errors("#main_form")
            if client_errors:
                msg = "; ".join(client_errors)
                log.warning(f"[Form] Validasi form mendeteksi field belum lengkap: {msg}")
                self._screenshot("error_activity_validation")
                return False, msg

            # Target tombol submit SPESIFIK di dalam #main_form (bukan .btn-primary acak!)
            submit_selectors = [
                "#main_form button[type='submit']",
                "form[action*='TambahNonKompetisi'] button[type='submit']",
                "#main_form input[type='submit']",
                "//form[@id='main_form']//button[contains(.,'Simpan')]",
            ]
            submit_btn = None
            for sel in submit_selectors:
                by = By.XPATH if sel.startswith("//") else By.CSS_SELECTOR
                found = self.driver.find_elements(by, sel)
                for btn in found:
                    if btn.is_displayed():
                        submit_btn = btn
                        break
                if submit_btn:
                    break

            if not submit_btn:
                return False, "Tombol 'Simpan Draft' di dalam #main_form tidak ditemukan"

            self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", submit_btn)
            self.browser.short_pause()
            # Tandai dokumen saat ini agar bisa mendeteksi POST reload meski URL tetap TambahNonKompetisi
            try:
                self.driver.execute_script("window.__ipbPreSubmit = true;")
            except Exception:
                pass
            self.driver.execute_script("arguments[0].click();", submit_btn)
            log.info("[Form] Tombol 'Simpan Draft' diklik, menunggu respon portal...")

            # Tunggu hingga salah satu terjadi: URL berpindah, SweetAlert error/sukses, atau POST selesai dengan error
            deadline = time.monotonic() + 20.0
            time.sleep(0.6)
            while time.monotonic() < deadline:
                current_url = (self.driver.current_url or "").lower()
                if "tambahnonkompetisi" not in current_url:
                    log.info(f"[Form] Form aktivitas tersimpan! Redirect ke: {self.driver.current_url}")
                    return True, ""

                swal_state, swal_msg = self._read_visible_swal()
                if swal_state == "error":
                    self._screenshot("error_activity_submit")
                    return False, swal_msg or "Portal mengembalikan error saat menyimpan aktivitas"
                if swal_state == "success":
                    self._dismiss_swal()
                    time.sleep(0.5)
                    return True, swal_msg

                ready = self.driver.execute_script("return document.readyState === 'complete';")
                if ready:
                    dom_errs = self._read_visible_validation_errors("#main_form")
                    if dom_errs:
                        self._screenshot("error_activity_validation")
                        return False, "; ".join(dom_errs)
                    # Jika halaman selesai reload POST dan tetap di TambahNonKompetisi, cek alert banner global
                    reloaded = not self.driver.execute_script("return !!window.__ipbPreSubmit;")
                    if reloaded:
                        page_errs = self._read_visible_validation_errors("body")
                        self._screenshot("error_activity_post")
                        return False, "; ".join(page_errs) if page_errs else "Portal menolak simpan aktivitas (cek pesan merah di Chrome)"

                time.sleep(0.35)

            # Timeout masih di halaman TambahNonKompetisi
            dom_errs = self._read_visible_validation_errors("#main_form")
            self._screenshot("error_activity_timeout")
            if dom_errs:
                return False, "; ".join(dom_errs)
            return False, "Halaman tidak berpindah setelah klik Simpan Draft (cek field wajib di Chrome)"

        except Exception as e:
            self._screenshot("error_activity_exception")
            return False, f"{type(e).__name__}: {e}"

    def _collect_client_validation_errors(self, form_selector: str) -> list[str]:
        """
        Jalankan jQuery .valid() pada form PLUS cek manual elemen Select2 yang wajib diisi
        (karena jQuery Validate secara default melewati <select> tersembunyi milik Select2).
        """
        try:
            errors = self.driver.execute_script(
                """
                const form = document.querySelector(arguments[0]);
                if (!form) return [];
                const out = [];
                if (typeof $ !== 'undefined' && $(form).valid) {
                    const ok = $(form).valid();
                    const validator = $(form).data('validator');
                    if (!ok && validator && validator.errorList && validator.errorList.length) {
                        for (const err of validator.errorList) {
                            const name = err.element ? (err.element.id || err.element.name || 'field') : 'field';
                            out.push(name + ': ' + err.message);
                        }
                    }
                }
                // Cek eksplisit semua field bertanda data-val-required (termasuk Select2 hidden)
                form.querySelectorAll('[data-val-required]').forEach(el => {
                    if (el.type === 'hidden') return;
                    const id = el.id || el.name || 'field';
                    if (el.type === 'radio') {
                        const checked = form.querySelector(`input[name="${el.name}"]:checked`);
                        if (!checked && !out.some(m => m.startsWith(el.name))) {
                            out.push(`${el.name}: wajib dipilih`);
                        }
                        return;
                    }
                    const val = (typeof $ !== 'undefined') ? $(el).val() : el.value;
                    const isEmpty = !val || (Array.isArray(val) && val.length === 0) || (typeof val === 'string' && !val.trim());
                    if (isEmpty && !out.some(m => m.startsWith(id))) {
                        out.push(`${id}: wajib diisi`);
                    }
                });
                return out;
                """,
                form_selector,
            )
            return errors or []
        except Exception:
            return []

    def _read_visible_validation_errors(self, form_selector: str) -> list[str]:
        """Baca pesan error validasi nyata yang sedang terlihat di DOM (abaikan tanda '*' label wajib)."""
        try:
            errs = self.driver.execute_script(
                """
                const root = document.querySelector(arguments[0]) || document;
                const sels = '.field-validation-error, .validation-summary-errors li, label.error, .alert-danger';
                const out = [];
                root.querySelectorAll(sels).forEach(el => {
                    if (el.classList.contains('field-validation-valid')) return;
                    if (el.offsetParent !== null) {
                        const t = (el.innerText || '').trim();
                        if (t && t !== '*' && !out.includes(t)) out.push(t);
                    }
                });
                return out;
                """,
                form_selector,
            )
            return errs or []
        except Exception:
            return []

    # ═══════════════════════════════════════════════════════════════════════
    #  2. FORM LOGBOOK ENTRY (MODAL)
    # ═══════════════════════════════════════════════════════════════════════

    def _read_visible_swal(self) -> tuple[str, str]:
        """
        Cek SweetAlert2 yang sedang tampil.
        Returns: ('none'|'loading'|'success'|'error', message)
        """
        try:
            res = self.driver.execute_script(
                """
                const popup = document.querySelector('.swal2-popup');
                if (!popup || popup.offsetParent === null) return ['none', ''];
                const title = (popup.querySelector('.swal2-title')?.innerText || '').trim();
                const content = (popup.querySelector('.swal2-html-container, .swal2-content')?.innerText || '').trim();
                const msg = [title, content].filter(Boolean).join(' - ');
                if (popup.querySelector('.swal2-loading') || msg.toLowerCase().includes('loading') || msg.toLowerCase().includes('mohon tunggu')) {
                    return ['loading', msg];
                }
                const isErr = !!popup.querySelector('.swal2-error, .swal2-icon-error, .swal2-warning') ||
                    /(gagal|error|salah|tidak valid|melebihi|duplikat|sudah ada|wajib)/i.test(msg);
                if (isErr) return ['error', msg];
                const isOk = !!popup.querySelector('.swal2-success, .swal2-icon-success') ||
                    /(berhasil|sukses|tersimpan)/i.test(msg);
                if (isOk) return ['success', msg];
                return ['none', msg];
                """
            )
            return (res[0], res[1]) if res else ("none", "")
        except Exception:
            return "none", ""

    def _dismiss_swal(self) -> None:
        """Tutup SweetAlert2 jika masih muncul agar tidak menghalangi klik."""
        try:
            self.driver.execute_script(
                """
                const btn = document.querySelector('.swal2-confirm, .swal2-close');
                if (btn && btn.offsetParent !== null) btn.click();
                document.querySelectorAll('.swal2-container').forEach(el => el.remove());
                document.body.classList.remove('swal2-shown', 'swal2-height-auto');
                """
            )
        except Exception:
            pass

    def has_tambah_logbook_button(self) -> bool:
        """Cek instan apakah tombol '+ Tambah' tersedia (tidak terkunci/difinalisasi)."""
        try:
            return bool(
                self.driver.execute_script(
                    """
                    if (document.querySelector("a.btn-tool span.fa-plus, a.btn-tool i.fa-plus")) return true;
                    const links = Array.from(document.querySelectorAll('a'));
                    return links.some(a => {
                        const oc = a.getAttribute('onclick') || '';
                        return oc.includes('Tambah') && oc.includes('aktivitasId');
                    });
                    """
                )
            )
        except Exception:
            return False

    def click_tambah_logbook(self) -> bool:
        """
        Klik tombol Tambah (+) di halaman logbook dan tunggu modal BARU benar-benar siap.
        Menandai modal lama (jika masih ada transisi fade-out) agar tidak pernah mengisi
        elemen #Keterangan/#Lokasi dari modal sebelumnya.
        """
        self._dismiss_swal()
        # Tutup modal lama jika masih terbuka agar tidak menghalangi klik + Tambah
        try:
            old_visible = self.driver.execute_script(
                "const k = document.getElementById('Keterangan'); return !!(k && k.offsetParent !== null);"
            )
            if old_visible:
                self._close_modal()
                WebDriverWait(self.driver, 5).until(
                    lambda d: not d.execute_script(
                        "const k = document.getElementById('Keterangan'); return !!(k && k.offsetParent !== null);"
                    )
                )
        except Exception:
            pass

        # Tandai elemen #Keterangan lama di DOM (jika masih tertinggal) agar bisa dibedakan dengan modal AJAX baru
        try:
            self.driver.execute_script(
                "const k = document.getElementById('Keterangan'); if (k) k.dataset.ipbOldModal = '1';"
            )
        except Exception:
            pass

        try:
            btn = WebDriverWait(self.driver, 10).until(
                EC.element_to_be_clickable(
                    (By.XPATH, "//a[contains(@class,'btn-tool') and (.//span[contains(@class,'fa-plus')] or .//i[contains(@class,'fa-plus')])] ")
                )
            )
            self.driver.execute_script("arguments[0].click();", btn)
        except TimeoutException:
            # Fallback via onclick
            clicked = False
            for a in self.driver.find_elements(By.TAG_NAME, "a"):
                oc = a.get_attribute("onclick") or ""
                if "Tambah" in oc and "aktivitasId" in oc:
                    self.driver.execute_script(oc)
                    clicked = True
                    break
            if not clicked:
                log.error("[Form] Tombol Tambah logbook tidak ditemukan")
                return False

        # Tunggu modal BARU (tanpa penanda lama) beserta #Keterangan & #Lokasi benar-benar tampil
        try:
            WebDriverWait(self.driver, 10).until(
                lambda d: d.execute_script(
                    """
                    const k = document.getElementById('Keterangan');
                    const l = document.getElementById('Lokasi');
                    if (!k || !l) return false;
                    if (k.dataset.ipbOldModal === '1') return false;
                    return k.offsetParent !== null && l.offsetParent !== null;
                    """
                )
            )
            self.browser.short_pause()
            self._dismiss_swal()
            return True
        except TimeoutException:
            # Fallback: jika portal me-reuse node modal yang sama tanpa mengganti DOM, pastikan visible
            try:
                WebDriverWait(self.driver, 3).until(EC.visibility_of_element_located((By.ID, "Keterangan")))
                self.browser.short_pause()
                return True
            except TimeoutException:
                log.error("[Form] Modal Tambah logbook tidak terbuka tepat waktu")
                return False

    def fill_logbook_entry(
        self,
        row: dict[str, Any],
        index: int,
        upload_docs: bool = True,
        docs_folder: Optional[str] = None,
        tipe_penyelenggaraan: str = "Hybrid",
    ) -> bool:
        """Isi satu entri logbook pada modal dengan verifikasi nilai untuk tiap field wajib."""
        tanggal = str(row.get("Tanggal", "") or "").strip()
        jenis = str(row.get("Jenis Kegiatan", "") or "").strip()
        label = f"[{index + 1}] {tanggal} — {jenis[:35]}"
        log.info(f"[Form] Mengisi logbook: {label}")

        try:
            if not self.click_tambah_logbook():
                return False

            # 1. Tanggal (#Waktu)
            if tanggal:
                self._set_datepicker_verified("Waktu", tanggal)

            # 2. Jam Mulai (#Tmw) & Jam Selesai (#Tsw)
            jam_mulai = self.format_time(str(row.get("Jam Mulai", "") or "").strip())
            jam_selesai = self.format_time(str(row.get("Jam Selesai", "") or "").strip())
            self._set_time_range(jam_mulai, jam_selesai)

            # 3. Jenis Kegiatan (#JenisLogbookKegiatanKampusMerdekaId)
            if jenis:
                self._set_select2_value("JenisLogbookKegiatanKampusMerdekaId", jenis)

            # 4. Deskripsi (#Keterangan) — WAJIB & DIVERIFIKASI (atasi bug Entry 6 & 8 kosong!)
            deskripsi = str(row.get("Deskripsi Kegiatan", "") or "").strip()
            if deskripsi:
                if not self._set_input_verified("Keterangan", deskripsi):
                    log.error(f"    [!] Field 'Keterangan' tetap kosong pada entri {index + 1}")
                    self._close_modal()
                    return False

            # 5. Lokasi (#Lokasi) — WAJIB & DIVERIFIKASI (atasi bug Entry 6 & 8 kosong!)
            lokasi = str(row.get("Tempat Pelaksanaan", "") or "").strip()
            if lokasi:
                if not self._set_input_verified("Lokasi", lokasi):
                    log.error(f"    [!] Field 'Lokasi' tetap kosong pada entri {index + 1}")
                    self._close_modal()
                    return False

            # 6. Tipe Penyelenggaraan (auto-deteksi dari Tempat Pelaksanaan, fallback config aktivitas)
            tipe_val = self.detect_is_luring_value(lokasi, tipe_penyelenggaraan)
            self._set_radio_by_name_value("IsLuring", tipe_val)

            # 7. Centang semua dosen pembimbing
            self._check_all_dosen_pembimbing()

            # 8. Upload foto dokumentasi (opsional & aman jika kosong)
            if upload_docs and docs_folder:
                doc_val = str(row.get("Dokumentasi", "") or "").strip()
                resolved = self.resolve_image_path(doc_val, deskripsi, docs_folder, base_dir=self.base_dir)
                if resolved:
                    self._upload_file("File", resolved)
                else:
                    log.info("    [i] Tidak ada foto cocok — lanjut tanpa upload")

            return True

        except Exception as e:
            log.error(f"[Form] Gagal isi entri {index + 1}: {type(e).__name__}: {e}")
            self._screenshot(f"error_logbook_{index + 1}")
            self._close_modal()
            return False

    def submit_logbook_entry(self, index: int, run_mode: str = "live") -> bool:
        """Submit satu entri logbook dan cek hasilnya secara pasti."""
        if run_mode != "live":
            log.info(f"[Form] [DRY RUN] Entri {index + 1} terisi valid (tidak di-submit)")
            self._close_modal()
            return True

        try:
            submit = WebDriverWait(self.driver, 8).until(
                EC.element_to_be_clickable(
                    (
                        By.CSS_SELECTOR,
                        ".modal.show input[type='submit'], .modal.in input[type='submit'], "
                        ".modal.show button[type='submit'], .modal.in button[type='submit'], "
                        "input.btn-primary.btn-flat, .modal button.btn-primary",
                    )
                )
            )
            self.driver.execute_script("arguments[0].click();", submit)

            # Tunggu hasil submit (modal tertutup, SweetAlert hasil, atau error validasi modal)
            deadline = time.monotonic() + 12.0
            while time.monotonic() < deadline:
                state, msg = self._read_visible_swal()
                if state == "error":
                    log.error(f"[Form] Entri {index + 1} DITOLAK portal: {msg}")
                    self._screenshot(f"error_submit_{index + 1}")
                    self._dismiss_swal()
                    self._close_modal()
                    return False
                if state == "success":
                    self._dismiss_swal()
                    # Pastikan modal benar-benar selesai tertutup sebelum lanjut ke entri berikutnya
                    try:
                        WebDriverWait(self.driver, 5).until(
                            lambda d: not d.execute_script(
                                "const k = document.getElementById('Keterangan'); return !!(k && k.offsetParent !== null);"
                            )
                        )
                    except TimeoutException:
                        self._close_modal()
                    log.info(f"[Form] ✓ Entri {index + 1} tersimpan! {f'({msg})' if msg else ''}")
                    return True

                modal_open = self.driver.execute_script(
                    "const k = document.getElementById('Keterangan'); return !!(k && k.offsetParent !== null);"
                )
                if not modal_open and state == "none":
                    log.info(f"[Form] ✓ Entri {index + 1} tersimpan!")
                    return True

                # Fail-fast jika validasi sisi klien di dalam modal menolak submit
                if state == "none" and modal_open:
                    modal_errs = self._read_visible_validation_errors(".modal")
                    if modal_errs:
                        log.error(f"[Form] Entri {index + 1} gagal validasi form: {'; '.join(modal_errs)}")
                        self._screenshot(f"error_validation_{index + 1}")
                        self._close_modal()
                        return False

                time.sleep(0.25)

            self._dismiss_swal()
            self._close_modal()
            log.warning(f"[Form] Timeout verifikasi simpan entri {index + 1}")
            return False

        except Exception as e:
            log.error(f"[Form] Gagal submit entri {index + 1}: {e}")
            self._dismiss_swal()
            self._close_modal()
            return False

    # ═══════════════════════════════════════════════════════════════════════
    #  3. VERIFIED FIELD HELPERS (INSTAN, AMAN, LINTAS OS)
    # ═══════════════════════════════════════════════════════════════════════

    def _set_input_verified(self, field_id: str, value: Optional[str], required: bool = True) -> bool:
        """
        Isi <input>/<textarea> secara instan via arguments[1] + event dispatch,
        lalu VERIFIKASI nilainya benar-benar tersimpan di DOM (fallback ke send_keys jika perlu).
        """
        if not value:
            return True

        try:
            el = WebDriverWait(self.driver, 6 if required else 2).until(
                EC.presence_of_element_located((By.ID, field_id))
            )
        except TimeoutException:
            if required:
                log.warning(f"    [!] Field '{field_id}' tidak ditemukan")
            return not required

        # Strategi 1: JS direct assignment via arguments[1] (100% aman dari kutip/newline & cepat!)
        try:
            self.driver.execute_script(
                """
                const el = arguments[0];
                const val = arguments[1];
                el.scrollIntoView({block: 'center'});
                el.focus();
                el.value = val;
                el.dispatchEvent(new Event('input', {bubbles: true}));
                el.dispatchEvent(new Event('change', {bubbles: true}));
                if (typeof $ !== 'undefined') { $(el).trigger('input').trigger('change'); }
                """,
                el,
                value,
            )
            actual = (el.get_attribute("value") or "").strip()
            if actual == value.strip():
                return True
        except Exception:
            pass

        # Strategi 2: Fallback keyboard lintas OS (COMMAND di macOS, CONTROL di Windows/Linux)
        try:
            el.click()
            el.send_keys(self.browser.select_all_key + "a")
            el.send_keys(Keys.DELETE)
            el.send_keys(value)
            actual = (el.get_attribute("value") or "").strip()
            if actual:
                return True
        except Exception as e:
            log.warning(f"    [!] Gagal isi field '{field_id}': {e}")

        return False

    def _set_datepicker_verified(self, field_id: str, value: str) -> bool:
        """Isi field datepicker (DD/MM/YYYY) via DateTimePicker API / JS + verifikasi."""
        if not value:
            return True
        try:
            el = WebDriverWait(self.driver, 6).until(EC.presence_of_element_located((By.ID, field_id)))
            self.driver.execute_script(
                """
                const el = arguments[0];
                const val = arguments[1];
                el.scrollIntoView({block: 'center'});
                try {
                    if (typeof $ !== 'undefined' && typeof moment !== 'undefined') {
                        const dtp = $(el).data('DateTimePicker');
                        if (dtp) { dtp.date(moment(val, 'DD/MM/YYYY')); }
                    }
                    if (typeof $ !== 'undefined' && $.fn && $.fn.datepicker && $(el).data('datepicker')) {
                        $(el).datepicker('update', val);
                    }
                } catch (e) {}
                if (!el.value || el.value.trim() !== val) {
                    el.value = val;
                    el.dispatchEvent(new Event('input', {bubbles: true}));
                    el.dispatchEvent(new Event('change', {bubbles: true}));
                    el.dispatchEvent(new Event('blur', {bubbles: true}));
                    if (typeof $ !== 'undefined') { $(el).trigger('change'); }
                }
                """,
                el,
                value,
            )
            actual = (el.get_attribute("value") or "").strip()
            if actual:
                return True

            # Fallback keyboard
            el.click()
            el.send_keys(self.browser.select_all_key + "a")
            el.send_keys(Keys.DELETE)
            el.send_keys(value)
            el.send_keys(Keys.TAB)
            return bool((el.get_attribute("value") or "").strip())
        except Exception as e:
            log.warning(f"    [!] Gagal isi datepicker '{field_id}': {e}")
            return False

    def _set_time_range(self, tmw_val: str, tsw_val: str) -> None:
        """Isi waktu mulai (#Tmw) dan selesai (#Tsw) via Bootstrap DateTimePicker + moment.js."""
        if not tmw_val and not tsw_val:
            return
        try:
            res = self.driver.execute_script(
                """
                const tmw = arguments[0];
                const tsw = arguments[1];
                try {
                    $('#Tsw').datetimepicker('options', { minDate: false });
                    $('#Tmw').datetimepicker('options', { maxDate: false });
                } catch(e) {}
                if (tmw) {
                    try { $('#Tmw').data('DateTimePicker').date(moment(tmw, 'HH:mm')); }
                    catch(e) { $('#Tmw').val(tmw).trigger('change'); }
                }
                if (tsw) {
                    try { $('#Tsw').data('DateTimePicker').date(moment(tsw, 'HH:mm')); }
                    catch(e) { $('#Tsw').val(tsw).trigger('change'); }
                }
                return { tmw: $('#Tmw').val(), tsw: $('#Tsw').val() };
                """,
                tmw_val,
                tsw_val,
            )
            log.debug(f"    [OK] Waktu: {res}")
        except Exception as e:
            log.warning(f"    [!] Fallback set time manual: {e}")
            if tmw_val:
                self._set_input_verified("Tmw", tmw_val, required=False)
            if tsw_val:
                self._set_input_verified("Tsw", tsw_val, required=False)

    def _set_select2_value(self, field_id: str, target_text: str) -> bool:
        """
        Pilih opsi <select>/Select2 secara instan via jQuery API (tanpa option.click()
        yang sering crash ElementNotInteractableException pada Select2 tersembunyi).
        Prioritas: exact match -> partial match -> trigger('change').
        """
        if not target_text:
            return False
        try:
            matched = self.driver.execute_script(
                """
                const id = arguments[0];
                const target = arguments[1].trim().toLowerCase();
                const sel = document.getElementById(id);
                if (!sel) return null;

                let chosen = null;
                for (const opt of sel.options) {
                    const txt = (opt.text || '').trim().toLowerCase();
                    if (opt.value && txt === target) { chosen = opt; break; }
                }
                if (!chosen) {
                    for (const opt of sel.options) {
                        const txt = (opt.text || '').trim().toLowerCase();
                        if (opt.value && txt.includes(target)) { chosen = opt; break; }
                    }
                }
                if (!chosen) return null;

                if (typeof $ !== 'undefined') {
                    $(sel).val(chosen.value).trigger('change');
                } else {
                    sel.value = chosen.value;
                    sel.dispatchEvent(new Event('change', {bubbles: true}));
                }
                return chosen.text.trim();
                """,
                field_id,
                target_text,
            )
            if matched:
                log.info(f"    [OK] Select '{field_id}' -> '{matched}'")
                return True
            log.warning(f"    [!] Opsi '{target_text}' tidak ditemukan di '{field_id}'")
            return False
        except Exception as e:
            log.warning(f"    [!] Gagal set select '{field_id}': {e}")
            return False

    def _set_soft_skills(self, field_id: str, values_str: str) -> bool:
        """
        Tunggu AJAX opsi Soft Skills selesai dimuat setelah pemilihan Kategori,
        lalu pilih seluruh opsi yang cocok sekaligus via jQuery Select2 API.
        """
        # Tunggu dinamis sampai AJAX selesai memuat opsi (max 8 detik)
        try:
            WebDriverWait(self.driver, 8).until(
                lambda d: d.execute_script(
                    "const s = document.getElementById(arguments[0]); return !!(s && s.options.length > 0);",
                    field_id,
                )
            )
        except TimeoutException:
            log.warning(f"    [!] Opsi AJAX '{field_id}' tidak muncul dalam 8 detik")
            return False

        vals = [v.strip() for v in values_str.split(",") if v.strip()]
        targets: list[str] = []
        for val in vals:
            mapped = val
            vl = val.lower()
            for en_key, id_val in SOFT_SKILLS_MAP.items():
                if en_key in vl:
                    mapped = id_val
                    break
            if mapped not in targets:
                targets.append(mapped)

        try:
            count = self.driver.execute_script(
                """
                const sel = document.getElementById(arguments[0]);
                const targets = arguments[1].map(t => t.toLowerCase());
                if (!sel) return 0;
                const matched = [];
                for (const opt of sel.options) {
                    if (!opt.value) continue;
                    const txt = (opt.text || '').trim().toLowerCase();
                    if (targets.some(t => txt.includes(t) || t.includes(txt))) {
                        matched.push(opt.value);
                    }
                }
                // Jika tidak ada kecocokan parsial, pilih semua opsi yang tersedia agar tidak gagal validasi wajib
                const finalVals = matched.length ? matched : Array.from(sel.options).filter(o => o.value).map(o => o.value);
                if (finalVals.length) {
                    $(sel).val(finalVals).trigger('change');
                }
                return finalVals.length;
                """,
                field_id,
                targets,
            )
            log.info(f"    [OK] Soft Skills '{field_id}' diisi ({count} opsi)")
            return bool(count)
        except Exception as e:
            log.warning(f"    [!] Gagal set Soft Skills '{field_id}': {e}")
            return False

    def _set_pembimbing_ipb(self, field_id: str, search_text: str) -> bool:
        """
        Pilih Dosen Pembimbing IPB dengan ID Pegawai ASLI dari server `/AjaxCombobox/Pegawai`.
        PENTING: Select2 ChosenPegawai portal memakai `tags: true` sehingga teks ketikan mentah
        muncul di urutan pertama sebagai tag palsu (bukan ID pegawai valid -> ditolak server!).
        Metode ini mengambil `{id, text}` asli langsung dari endpoint portal lalu memilihnya,
        dengan fallback UI yang secara ketat mengabaikan tag palsu.
        """
        if not search_text:
            return False

        # Strategi 1 (Instan & 100% Akurat): Query /AjaxCombobox/Pegawai langsung di konteks sesi halaman
        try:
            picked = self.driver.execute_async_script(
                """
                const fieldId = arguments[0];
                const query = arguments[1].trim();
                const done = arguments[arguments.length - 1];
                fetch('/AjaxCombobox/Pegawai?search=' + encodeURIComponent(query), { credentials: 'same-origin' })
                    .then(r => r.json())
                    .then(items => {
                        if (!Array.isArray(items) || !items.length) {
                            return done({ ok: false, reason: 'empty_results' });
                        }
                        const ql = query.toLowerCase();
                        const chosen = items.find(it => (it.text || '').toLowerCase().includes(ql)) || items[0];
                        const sel = document.getElementById(fieldId);
                        if (!sel) return done({ ok: false, reason: 'select_not_found' });
                        const idStr = String(chosen.id);
                        const txtStr = String(chosen.text || '');
                        let opt = Array.from(sel.options).find(o => o.value === idStr);
                        if (!opt) {
                            opt = new Option(txtStr, idStr, true, true);
                            sel.appendChild(opt);
                        } else {
                            opt.selected = true;
                        }
                        if (typeof $ !== 'undefined') {
                            $(sel).val([idStr]).trigger('change');
                        } else {
                            sel.dispatchEvent(new Event('change', { bubbles: true }));
                        }
                        done({ ok: true, id: idStr, text: txtStr });
                    })
                    .catch(err => done({ ok: false, reason: String(err) }));
                """,
                field_id,
                search_text,
            )
            if isinstance(picked, dict) and picked.get("ok"):
                log.info(
                    f"    [OK] Pembimbing IPB '{field_id}' -> '{picked.get('text')}' (id={picked.get('id')})"
                )
                return True
            log.debug(f"    [d] Fetch /AjaxCombobox/Pegawai fallback ({picked}), mencoba via UI...")
        except Exception as e:
            log.debug(f"    [d] Fetch /AjaxCombobox/Pegawai exception: {e}")

        # Strategi 2 (Fallback UI): Abaikan tag palsu yang teksnya sama persis dengan query mentah!
        return self._set_select2_ajax_search(field_id, search_text, ignore_raw_tag=True)

    def _set_select2_ajax_search(
        self, field_id: str, search_text: str, ignore_raw_tag: bool = False
    ) -> bool:
        """
        Isi Select2 berbasis AJAX secara atomik (anti StaleElementReferenceException) dengan retry otomatis.
        Jika `ignore_raw_tag=True`, mengabaikan tag palsu Select2 `tags:true` yang hanya mengulang input mentah.
        """
        if not search_text:
            return False

        for attempt in (1, 2):
            self._close_open_select2()
            try:
                select_el = self.driver.find_element(By.ID, field_id)
                container = select_el.find_element(
                    By.XPATH, "following-sibling::span[contains(@class, 'select2-container')]"
                )
                self.driver.execute_script("arguments[0].scrollIntoView({block:'center'});", container)

                multi_inputs = container.find_elements(By.CSS_SELECTOR, "input.select2-search__field")
                if multi_inputs:
                    search_box = multi_inputs[0]
                    self.driver.execute_script("arguments[0].click(); arguments[0].focus();", search_box)
                else:
                    self.driver.execute_script(f"$('#{field_id}').select2('open');")
                    search_box = WebDriverWait(self.driver, 4).until(
                        EC.presence_of_element_located(
                            (By.CSS_SELECTOR, ".select2-container--open input.select2-search__field")
                        )
                    )

                search_box.send_keys(self.browser.select_all_key + "a")
                search_box.send_keys(Keys.DELETE)
                search_box.send_keys(search_text)
                self.driver.execute_script("$(arguments[0]).trigger('input').trigger('keyup');", search_box)

                # Polling atomik di dalam JS: pilih opsi tepat saat hasil AJAX asli muncul (nol stale element!)
                chosen_text = WebDriverWait(self.driver, 8, poll_frequency=0.25).until(
                    lambda d: d.execute_script(
                        """
                        const fieldId = arguments[0];
                        const needle = arguments[1].trim().toLowerCase();
                        const ignoreRawTag = arguments[2];
                        const skipWords = ['pilih', 'mencari', 'searching', 'loading', 'memuat', 'tidak ada hasil', 'no results', 'ketik', 'masukkan'];
                        let opts = Array.from(document.querySelectorAll(`#select2-${fieldId}-results .select2-results__option`));
                        if (!opts.length) {
                            opts = Array.from(document.querySelectorAll('.select2-container--open .select2-results__option'));
                        }
                        const valid = opts.filter(o => {
                            if (o.getAttribute('aria-disabled') === 'true') return false;
                            if (o.classList.contains('loading-results')) return false;
                            const txt = (o.innerText || '').trim();
                            if (!txt) return false;
                            const tl = txt.toLowerCase();
                            if (skipWords.some(w => tl.includes(w))) return false;
                            if (ignoreRawTag && tl === needle) return false;
                            return true;
                        });
                        if (!valid.length) return false;

                        let target = valid.find(o => (o.innerText || '').toLowerCase().includes(needle)) || valid[0];
                        const chosenLabel = (target.innerText || '').trim();
                        target.dispatchEvent(new MouseEvent('mousedown', {bubbles: true}));
                        target.dispatchEvent(new MouseEvent('mouseup', {bubbles: true}));
                        target.click();
                        return chosenLabel;
                        """,
                        field_id,
                        search_text,
                        ignore_raw_tag,
                    )
                )

                self.browser.short_pause()
                selected_vals = self.driver.execute_script("return $(document.getElementById(arguments[0])).val();", field_id)
                if selected_vals:
                    log.info(f"    [OK] Select2 AJAX '{field_id}' -> '{chosen_text}'")
                    return True
                log.debug(f"    [d] Percobaan {attempt} '{field_id}' belum tersimpan, mengulang...")

            except Exception as e:
                log.warning(f"    [!] Percobaan {attempt} Select2 AJAX '{field_id}' ('{search_text}'): {e}")
            finally:
                self._close_open_select2()

        return False

    def _set_radio_by_name_value(self, name: str, value: str) -> bool:
        """Set radio button secara presisi berdasarkan attribute name & value + trigger event."""
        try:
            ok = self.driver.execute_script(
                """
                const radios = document.querySelectorAll(`input[type="radio"][name="${arguments[0]}"]`);
                for (const r of radios) {
                    if ((r.value || '') === arguments[1]) {
                        r.checked = true;
                        r.dispatchEvent(new Event('click', {bubbles: true}));
                        r.dispatchEvent(new Event('change', {bubbles: true}));
                        if (typeof $ !== 'undefined') { $(r).prop('checked', true).trigger('click').trigger('change'); }
                        return true;
                    }
                }
                return false;
                """,
                name,
                value,
            )
            if ok:
                log.debug(f"    [OK] Radio '{name}' = '{value}'")
            return bool(ok)
        except Exception as e:
            log.warning(f"    [!] Gagal set radio '{name}'='{value}': {e}")
            return False

    def _check_all_dosen_pembimbing(self) -> None:
        """Centang semua checkbox dosen pembimbing di modal logbook."""
        try:
            checked = self.driver.execute_script(
                """
                let count = 0;
                document.querySelectorAll("input[name*='ListDosenPembimbing'][type='checkbox']").forEach(cb => {
                    if (cb.offsetParent !== null && !cb.checked) {
                        cb.click();
                        count++;
                    }
                });
                return count;
                """
            )
            if checked:
                log.debug(f"    [OK] {checked} dosen pembimbing dicentang")
        except Exception as e:
            log.warning(f"    [!] Gagal centang dosen pembimbing: {e}")

    def _upload_file(self, field_id: str, file_path: str) -> None:
        """Upload file ke input[type=file]."""
        try:
            el = self.driver.find_element(By.ID, field_id)
            el.send_keys(str(Path(file_path).resolve()))
            self.browser.short_pause()
            log.info(f"    [OK] Foto diupload: {Path(file_path).name}")
        except Exception as e:
            log.warning(f"    [!] Gagal upload file: {e}")

    def _close_modal(self) -> None:
        try:
            self.driver.execute_script(
                """
                const btn = document.querySelector('.modal.show button.close, .modal.in button.close, button[data-dismiss="modal"]');
                if (btn) btn.click();
                """
            )
            self.browser.short_pause()
        except Exception:
            pass

    def _close_open_select2(self) -> None:
        try:
            self.driver.execute_script(
                """
                if (typeof $ !== 'undefined') {
                    $('select').each(function() {
                        if ($(this).data('select2')) { $(this).select2('close'); }
                    });
                }
                """
            )
        except Exception:
            pass

    def _screenshot(self, name: str) -> None:
        """Simpan screenshot error ke folder logs/errors/ (sudah di-gitignore)."""
        try:
            err_dir = self.base_dir / "logs" / "errors"
            err_dir.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            fpath = err_dir / f"{name}_{ts}.png"
            self.driver.save_screenshot(str(fpath))
            log.info(f"    [Screenshot] {fpath}")
        except Exception:
            pass

    # ═══════════════════════════════════════════════════════════════════════
    #  4. PURE STATIC HELPERS (MUDAH DIUJI UNIT TEST)
    # ═══════════════════════════════════════════════════════════════════════

    @staticmethod
    def format_time(raw: str) -> str:
        """Konversi waktu ('8:00:00', '08:00', '0.333333') ke format 'HH:MM'."""
        raw = (raw or "").strip()
        if not raw:
            return ""
        try:
            frac = float(raw)
            if 0 < frac < 1:
                total_minutes = round(frac * 24 * 60)
                h, m = divmod(total_minutes, 60)
                return f"{h:02d}:{m:02d}"
        except ValueError:
            pass
        parts = raw.replace(".", ":").split(":")
        if len(parts) >= 2:
            try:
                return f"{int(parts[0]):02d}:{int(parts[1]):02d}"
            except ValueError:
                pass
        return raw

    @staticmethod
    def detect_is_luring_value(tempat_pelaksanaan: str, default_tipe: str = "Hybrid") -> str:
        """
        Tentukan value radio IsLuring dari kolom 'Tempat Pelaksanaan' atau fallback tipe aktivitas:
          - Online / Daring  -> 'false'
          - Offline / Luring -> 'true'
          - Hybrid           -> ''
        """
        src = (tempat_pelaksanaan or "").strip().lower()
        if re.search(r"\b(online|daring|zoom|ipb class|website)\b", src):
            return "false"
        if re.search(r"\b(offline|luring)\b", src):
            return "true"
        if re.search(r"\bhybrid\b", src):
            return ""

        fb = (default_tipe or "Hybrid").strip().lower()
        if fb in ("online", "daring"):
            return "false"
        if fb in ("offline", "luring"):
            return "true"
        return ""

    @staticmethod
    def find_user_certificate_file(
        activity_config: dict[str, Any],
        base_dir: Optional[Path] = None,
    ) -> Optional[str]:
        """Cari file sertifikat pribadi user (`*sertifikat*.pdf/.jpg/.jpeg/.png`) di folder docs aktivitas."""
        root = base_dir or Path(__file__).resolve().parent.parent
        allowed_exts = {".pdf", ".png", ".jpg", ".jpeg"}
        docs_folder = activity_config.get("docs_base_folder")
        if not docs_folder:
            return None
        dpath = Path(docs_folder)
        if not dpath.is_absolute():
            dpath = root / dpath
        if dpath.exists() and dpath.is_dir():
            for f in sorted(dpath.iterdir()):
                if f.is_file() and f.suffix.lower() in allowed_exts and "sertifikat" in f.stem.lower():
                    return str(f.resolve())
        return None

    @staticmethod
    def resolve_dokumen_pendukung_file(
        activity_config: dict[str, Any],
        base_dir: Optional[Path] = None,
    ) -> Optional[str]:
        """
        Cari file lampiran Dokumen Pendukung (wajib 'harus' saat Simpan Draft di TambahNonKompetisi):
          1. Prioritas 1: File sertifikat pribadi user (`*sertifikat*.pdf/.jpg/.jpeg/.png`) di `docs_base_folder`
          2. Prioritas 2: File default dari `dokumen_pendukung_file` di config/activities.json
          3. Fallback: Gambar valid pertama yang tersedia di `docs_base_folder` atau `docs/OMB`
        """
        root = base_dir or Path(__file__).resolve().parent.parent
        allowed_exts = {".pdf", ".png", ".jpg", ".jpeg"}

        user_cert = FormFiller.find_user_certificate_file(activity_config, base_dir=root)
        if user_cert:
            return user_cert

        # 2. Cek file default di config/activities.json
        cfg_file = activity_config.get("dokumen_pendukung_file")
        if cfg_file:
            fpath = Path(cfg_file)
            if not fpath.is_absolute():
                fpath = root / fpath
            if fpath.exists() and fpath.is_file() and fpath.suffix.lower() in allowed_exts:
                return str(fpath.resolve())

        # 3. Fallback ke gambar valid pertama di folder docs aktivitas atau docs/OMB
        docs_folder = activity_config.get("docs_base_folder")
        fallback_dirs = []
        if docs_folder:
            dp = Path(docs_folder)
            fallback_dirs.append(dp if dp.is_absolute() else root / dp)
        fallback_dirs.append(root / "docs" / "OMB")

        for folder in fallback_dirs:
            if folder.exists() and folder.is_dir():
                for f in sorted(folder.iterdir()):
                    if f.is_file() and f.suffix.lower() in allowed_exts:
                        return str(f.resolve())
        return None

    @staticmethod
    def resolve_image_path(
        doc_value: str,
        deskripsi_value: str,
        docs_folder: str,
        base_dir: Optional[Path] = None,
    ) -> Optional[str]:
        """
        Cari file dokumentasi secara akurat:
          1. Exact match nama file (dengan atau tanpa ekstensi .jpg/.png/.pdf)
          2. Smart fuzzy fallback yang MEMPERTAHANKAN angka (agar 'Harmoni 2' tidak pernah
             salah cocok dengan 'Harmoni 1', dan 'Day 2' tidak cocok dengan 'Day 1').
        """
        if not docs_folder:
            return None
        target_dir = Path(docs_folder)
        if not target_dir.is_absolute() and base_dir is not None:
            target_dir = base_dir / target_dir
        if not target_dir.exists() or not target_dir.is_dir():
            return None

        query = (doc_value or "").strip()
        if not query or query.upper() in ("NONE", "TANPA DOKUMENTASI", "-"):
            return None
        # Lewati instruksi catatan manusia dari sheet (mis. "Masukin foto kamu...")
        if any(phrase in query.lower() for phrase in ("masukin foto", "masing-masing", "lampirkan hasil", "screenshoot hasil")):
            return None

        # 1. Exact match (case-insensitive lintas OS — penting untuk Linux!)
        files = [p for p in target_dir.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTENSIONS]
        if not files:
            return None

        query_lower = query.lower()
        query_stem_lower = (
            Path(query).stem.lower()
            if Path(query).suffix.lower() in IMAGE_EXTENSIONS
            else query_lower
        )
        for f in files:
            if (
                f.name.lower() == query_lower
                or f.stem.lower() == query_lower
                or f.stem.lower() == query_stem_lower
            ):
                return str(f)

        # Jika query memakai prefix nomor urut slot (mis. "01_..."), jangan pernah
        # salah cocok ke file milik slot nomor lain (mis. "03_..." atau "06_...").
        slot_match = re.match(r"^(\d+)[_-]+", query_stem_lower)
        q_slot = int(slot_match.group(1)) if slot_match else None

        # 2. Smart token match yang mempertahankan angka (mis. harmoni 2 != harmoni 1)
        def tokenize(text: str) -> tuple[set[str], set[str], dict[str, set[str]]]:
            # Hapus angka versi/salinan dalam tanda kurung seperti "(2)" agar tidak mengacaukan nomor hari/sesi
            cleaned = re.sub(r"\(\s*\d+\s*\)", " ", text.lower())
            tokens = re.findall(r"[a-z0-9]+", cleaned)
            words = {t for t in tokens if len(t) >= 2 and not t.isdigit()}
            nums = {t.lstrip("0") or "0" for t in tokens if t.isdigit()}
            # Pasangan kata+angka berdekatan, mis. "day 5" / "harmoni 2" -> {"day": {"5"}}
            pair_map: dict[str, set[str]] = {}
            for i in range(len(tokens) - 1):
                if not tokens[i].isdigit() and tokens[i + 1].isdigit():
                    pair_map.setdefault(tokens[i], set()).add(tokens[i + 1].lstrip("0") or "0")
            return words, nums, pair_map

        query_no_prefix = re.sub(r"^\d+[_-]+", "", query_stem_lower) if q_slot is not None else query
        q_words, q_nums, q_pair_map = tokenize(query_no_prefix)
        if not q_words and deskripsi_value:
            q_words, q_nums, q_pair_map = tokenize(deskripsi_value)

        best_file: Optional[Path] = None
        best_score = 0.0

        for f in files:
            f_slot_match = re.match(r"^(\d+)[_-]+", f.stem.lower())
            f_slot = int(f_slot_match.group(1)) if f_slot_match else None
            if q_slot is not None and f_slot is not None and q_slot != f_slot:
                continue

            # Abaikan prefix urutan seperti "09_" saat mengekstrak nomor konten file
            stem_no_prefix = re.sub(r"^\d+[_-]+", "", f.stem)
            f_words, f_nums, f_pair_map = tokenize(stem_no_prefix)

            common_words = q_words & f_words
            if not common_words:
                continue

            # Tolak jika kata kunci bernomor sama tapi angkanya berbeda (mis. "day 2" vs "day 1",
            # "challenge 3" vs "challenge 2"), meskipun keduanya sama-sama memuat angka lain seperti "7"
            pair_conflict = False
            matched_pairs = 0
            for key, q_vals in q_pair_map.items():
                if key in f_pair_map:
                    overlap = q_vals & f_pair_map[key]
                    if not overlap:
                        pair_conflict = True
                        break
                    matched_pairs += len(overlap)
            if pair_conflict:
                continue

            # Jika query & file sama-sama menyebut nomor spesifik (mis. "day 5" vs "day 2"),
            # tolak kandidat yang nomornya bertentangan!
            if q_nums and f_nums and not (q_nums & f_nums):
                continue

            score = (
                sum(len(w) for w in common_words)
                + (6.0 * len(q_nums & f_nums))
                + (12.0 * matched_pairs)
            )
            if score > best_score:
                best_score = score
                best_file = f

        if best_file and best_score >= 4.0:
            log.info(f"    [OK] Dokumentasi cocok: '{query}' -> {best_file.name}")
            return str(best_file)

        return None
