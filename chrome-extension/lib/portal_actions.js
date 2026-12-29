/**
 * lib/portal_actions.js
 * Kumpulan fungsi atomik yang dijalankan langsung di MAIN world halaman studentportal.ipb.ac.id
 * via `chrome.scripting.executeScript({ target: { tabId }, world: "MAIN", func, args })`.
 *
 * ATURAN KETAT MV3:
 * Setiap fungsi yang diekspor di file ini WAJIB 100% SELF-CONTAINED (tidak boleh merujuk
 * variabel/fungsi di luar tubuh fungsi tersebut), karena Chrome menserialisasi `func.toString()`.
 */

export function checkPortalSessionInPage() {
  const url = String(window.location.href || "");
  const low = url.toLowerCase();
  const isPortal = low.includes("studentportal.ipb.ac.id");
  const uEl = document.getElementById("Username");
  const loginFormVisible = !!(uEl && uEl.offsetParent !== null);
  const isLoggedIn = isPortal && !low.includes("/account/login") && !low.includes("/login") && !loginFormVisible;

  let userName = "";
  const profileSelectors = [
    ".user-panel .info p",
    ".user-panel .info a",
    ".navbar-nav .user-menu .hidden-xs",
    ".dropdown-user .username",
  ];
  for (const sel of profileSelectors) {
    const el = document.querySelector(sel);
    if (el && el.textContent && el.textContent.trim()) {
      userName = el.textContent.trim();
      break;
    }
  }
  return { isPortal, isLoggedIn, url, userName };
}

export async function readAktivitasTableInPage() {
  // Expand DataTables jika ada pagination
  try {
    const sel = document.querySelector("select[name*='_length']");
    if (sel && sel.options.length > 0) {
      let bestVal = sel.options[sel.options.length - 1].value;
      for (const o of sel.options) {
        if (o.value === "-1" || o.value === "100") {
          bestVal = o.value;
          break;
        }
      }
      if (sel.value !== bestVal) {
        sel.value = bestVal;
        sel.dispatchEvent(new Event("change", { bubbles: true }));
        await new Promise((r) => setTimeout(r, 350));
      }
    }
  } catch (_) {}

  const rows = Array.from(document.querySelectorAll("table tbody tr, .table tbody tr"));
  const rowsCells = [];
  const rowLinks = [];

  for (const row of rows) {
    const cells = Array.from(row.querySelectorAll("td"));
    rowsCells.push(cells.map((c) => (c.innerText || "").trim()));

    let logbookHref = "";
    let detailHref = "";
    for (const a of Array.from(row.querySelectorAll("a"))) {
      const href = a.href || a.getAttribute("href") || "";
      const title = (a.getAttribute("title") || "").toLowerCase();
      const text = (a.innerText || "").toLowerCase();
      const hLow = href.toLowerCase();
      if (!href || hLow.startsWith("javascript")) continue;

      if (!logbookHref && (hLow.includes("logaktivitas") || hLow.includes("logbook") || title === "log" || text.includes("logbook"))) {
        logbookHref = href;
      }
      if (!detailHref && hLow.includes("detailnonkompetisi")) {
        detailHref = href;
      }
    }
    rowLinks.push({ logbookHref, detailHref });
  }

  return { rowsCells, rowLinks, url: window.location.href };
}

export function extractLogbookFromDetailInPage() {
  const cur = String(window.location.href || "").toLowerCase();
  if (cur.includes("logaktivitas") || cur.includes("logbook")) {
    return window.location.href;
  }
  for (const a of Array.from(document.querySelectorAll("a"))) {
    const href = a.href || a.getAttribute("href") || "";
    const hLow = href.toLowerCase();
    if (href && !hLow.startsWith("javascript") && (hLow.includes("logaktivitas") || hLow.includes("logbook"))) {
      return href;
    }
  }
  return "";
}

export async function fillActivityFormInPage(config, certPayload, shouldHighlightCert) {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const warnings = [];

  const setSelect2 = (id, targetText) => {
    if (!targetText) return false;
    const sel = document.getElementById(id);
    if (!sel) {
      warnings.push(`Select #${id} tidak ditemukan`);
      return false;
    }
    const target = String(targetText).trim().toLowerCase();
    let chosen = null;
    for (const opt of sel.options) {
      if (opt.value && (opt.text || "").trim().toLowerCase() === target) {
        chosen = opt;
        break;
      }
    }
    if (!chosen) {
      for (const opt of sel.options) {
        if (opt.value && (opt.text || "").trim().toLowerCase().includes(target)) {
          chosen = opt;
          break;
        }
      }
    }
    if (!chosen) {
      warnings.push(`Opsi '${targetText}' tidak ditemukan di #${id}`);
      return false;
    }
    if (typeof window.$ !== "undefined") {
      window.$(sel).val(chosen.value).trigger("change");
    } else {
      sel.value = chosen.value;
      sel.dispatchEvent(new Event("change", { bubbles: true }));
    }
    return true;
  };

  const setInput = (id, val, required = true) => {
    if (val === undefined || val === null || val === "") return true;
    const el = document.getElementById(id);
    if (!el) {
      if (required) warnings.push(`Input #${id} tidak ditemukan`);
      return !required;
    }
    el.scrollIntoView({ block: "center" });
    el.focus();
    el.value = String(val);
    el.dispatchEvent(new Event("input", { bubbles: true }));
    el.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof window.$ !== "undefined") {
      window.$(el).trigger("input").trigger("change");
    }
    return true;
  };

  const setDatepicker = (id, val) => {
    if (!val) return true;
    const el = document.getElementById(id);
    if (!el) {
      warnings.push(`Datepicker #${id} tidak ditemukan`);
      return false;
    }
    try {
      if (typeof window.$ !== "undefined" && typeof window.moment !== "undefined") {
        const dtp = window.$(el).data("DateTimePicker");
        if (dtp) dtp.date(window.moment(val, "DD/MM/YYYY"));
      }
      if (typeof window.$ !== "undefined" && window.$.fn && window.$.fn.datepicker && window.$(el).data("datepicker")) {
        window.$(el).datepicker("update", val);
      }
    } catch (_) {}
    if (!el.value || el.value.trim() !== val) {
      el.value = val;
      el.dispatchEvent(new Event("input", { bubbles: true }));
      el.dispatchEvent(new Event("change", { bubbles: true }));
      el.dispatchEvent(new Event("blur", { bubbles: true }));
      if (typeof window.$ !== "undefined") window.$(el).trigger("change");
    }
    return true;
  };

  const setRadio = (name, value) => {
    const radios = document.querySelectorAll(`input[type="radio"][name="${name}"]`);
    for (const r of radios) {
      if ((r.value || "") === value) {
        r.checked = true;
        r.dispatchEvent(new Event("click", { bubbles: true }));
        r.dispatchEvent(new Event("change", { bubbles: true }));
        if (typeof window.$ !== "undefined") {
          window.$(r).prop("checked", true).trigger("click").trigger("change");
        }
        return true;
      }
    }
    return false;
  };

  const injectFile = (id, payload) => {
    if (!payload || !payload.base64) return false;
    const el = document.getElementById(id);
    if (!el) return false;
    const bin = atob(payload.base64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const file = new File([bytes], payload.name || "dokumen.jpg", { type: payload.type || "image/jpeg" });
    const dt = new DataTransfer();
    dt.items.add(file);
    el.files = dt.files;
    el.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof window.$ !== "undefined") window.$(el).trigger("change");
    return !!(el.files && el.files.length > 0);
  };

  if (!document.getElementById("Judul")) {
    return { ok: false, error: "Halaman form Tambah Aktivitas (#Judul) tidak ditemukan.", warnings };
  }

  // 1-2. Tahun Semester & Kelompok Kegiatan (memicu AJAX Soft Skills)
  setSelect2("TahunSemesterId", config.tahun_semester_text);
  setSelect2("KategoriAktivitasKampusMerdekaId", config.kelompok_kegiatan_text || "Pelatihan");

  // 3-14. Field teks, tanggal, lokasi, radio, jabatan, jumlah peserta
  setInput("Judul", config.nama_kegiatan);
  setInput("Deskripsi", config.deskripsi);
  setInput("Penyelenggara", config.penyelenggara);
  setSelect2("LevelAktivitasKampusMerdekaId", config.skala_kegiatan_text || "IPB");
  setDatepicker("Tmt", config.tanggal_mulai);
  setDatepicker("Tst", config.tanggal_selesai);
  setSelect2("NegaraId", config.negara_text || "Indonesia");
  await sleep(180);
  if (config.kota) setSelect2("KotaKabupatenId", config.kota);
  setInput("Lokasi", config.lokasi, false);

  const tipeLow = String(config.tipe_penyelenggaraan || "Hybrid").toLowerCase();
  const isLuringVal = tipeLow === "online" || tipeLow === "daring" ? "false" : tipeLow === "offline" || tipeLow === "luring" ? "true" : "";
  setRadio("IsLuring", isLuringVal);

  const kepLow = String(config.kepesertaan || "Individu").toLowerCase();
  setRadio("IsKelompok", kepLow.includes("kelompok") ? "true" : "false");

  setSelect2("JabatanKeikutSertaanKegiatanId", config.jabatan_text || "Peserta");
  if (config.jumlah_peserta) setInput("JumlahPeserta", config.jumlah_peserta);

  // 15. Dokumen Pendukung (Nama, Link, & File Sertifikat/SK)
  setInput("ListDokumenPendukung_0__Nama", config.dokumen_pendukung_nama || "Sertifikat Kegiatan");
  if (config.dokumen_pendukung_link) {
    setInput("ListDokumenPendukung_0__Link", config.dokumen_pendukung_link, false);
  }
  let hasCertSelected = false;
  if (certPayload) {
    hasCertSelected = injectFile("ListDokumenPendukung_0__File", certPayload);
  }

  // 16. Soft Skills (tunggu AJAX Kategori selesai max 8 detik)
  let softSkillsCount = 0;
  if (config.soft_skills) {
    const deadline = Date.now() + 8000;
    let softSel = document.getElementById("ListSoftSkillId");
    while (Date.now() < deadline && (!softSel || softSel.options.length === 0)) {
      await sleep(200);
      softSel = document.getElementById("ListSoftSkillId");
    }
    if (softSel && softSel.options.length > 0) {
      const targets = String(config.soft_skills)
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean);
      const matched = [];
      for (const opt of softSel.options) {
        if (!opt.value) continue;
        const txt = (opt.text || "").trim().toLowerCase();
        if (targets.some((t) => txt.includes(t) || t.includes(txt))) {
          matched.push(opt.value);
        }
      }
      const finalVals = matched.length ? matched : Array.from(softSel.options).filter((o) => o.value).map((o) => o.value);
      if (finalVals.length && typeof window.$ !== "undefined") {
        window.$(softSel).val(finalVals).trigger("change");
        softSkillsCount = finalVals.length;
      }
    } else {
      warnings.push("Opsi AJAX Soft Skills tidak muncul dalam 8 detik");
    }
  }

  // 17. Pembimbing IPB via /AjaxCombobox/Pegawai
  let pembimbingText = "";
  if (config.pembimbing_ipb) {
    try {
      const q = String(config.pembimbing_ipb).trim();
      const resp = await fetch("/AjaxCombobox/Pegawai?search=" + encodeURIComponent(q), {
        credentials: "same-origin",
      });
      const items = await resp.json();
      if (Array.isArray(items) && items.length > 0) {
        const ql = q.toLowerCase();
        const chosen = items.find((it) => String(it.text || "").toLowerCase().includes(ql)) || items[0];
        const sel = document.getElementById("ListDosenPembimbingId");
        if (sel) {
          const idStr = String(chosen.id);
          const txtStr = String(chosen.text || "");
          let opt = Array.from(sel.options).find((o) => o.value === idStr);
          if (!opt) {
            opt = new Option(txtStr, idStr, true, true);
            sel.appendChild(opt);
          } else {
            opt.selected = true;
          }
          if (typeof window.$ !== "undefined") {
            window.$(sel).val([idStr]).trigger("change");
          } else {
            sel.dispatchEvent(new Event("change", { bubbles: true }));
          }
          pembimbingText = txtStr;
        }
      } else {
        warnings.push(`Pembimbing '${q}' tidak ditemukan di server`);
      }
    } catch (err) {
      warnings.push(`Gagal query pembimbing: ${String(err)}`);
    }
  }

  const certEl = document.getElementById("ListDokumenPendukung_0__File");
  hasCertSelected = !!(certEl && ((certEl.files && certEl.files.length > 0) || (certEl.value || "").trim()));

  if (!hasCertSelected && shouldHighlightCert && certEl) {
    certEl.scrollIntoView({ behavior: "smooth", block: "center" });
    const box = certEl.closest(".form-group") || certEl;
    box.style.outline = "3px solid #f59e0b";
    box.style.backgroundColor = "#fef3c7";
    box.style.padding = "8px";
    box.style.borderRadius = "6px";
  }

  return { ok: true, warnings, hasCertSelected, softSkillsCount, pembimbingText };
}

export function attachFileToInputInPage(fieldId, payload) {
  const el = document.getElementById(fieldId);
  if (!el || !payload || !payload.base64) return { ok: false };
  const bin = atob(payload.base64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const file = new File([bytes], payload.name || "dokumen.jpg", { type: payload.type || "image/jpeg" });
  const dt = new DataTransfer();
  dt.items.add(file);
  el.files = dt.files;
  el.dispatchEvent(new Event("change", { bubbles: true }));
  if (typeof window.$ !== "undefined") window.$(el).trigger("change");
  return { ok: !!(el.files && el.files.length > 0), fileName: file.name };
}

export function highlightFileInputInPage(fieldId) {
  const el = document.getElementById(fieldId);
  if (!el) return false;
  el.scrollIntoView({ behavior: "smooth", block: "center" });
  const box = el.closest(".form-group") || el;
  box.style.outline = "3px solid #f59e0b";
  box.style.backgroundColor = "#fef3c7";
  box.style.padding = "8px";
  box.style.borderRadius = "6px";
  return true;
}

export function checkFileInputSelectedInPage(fieldId) {
  const el = document.getElementById(fieldId);
  if (!el) return { exists: false, selected: false, fileName: "" };
  const hasFiles = !!(el.files && el.files.length > 0);
  const fileName = hasFiles ? el.files[0].name : (el.value || "").trim();
  return { exists: true, selected: hasFiles || Boolean(fileName), fileName };
}

export function clickSubmitActivityInPage() {
  const form = document.querySelector("#main_form");
  if (!form) return { clicked: false, errors: ["Form #main_form tidak ditemukan"] };

  const out = [];
  try {
    if (typeof window.$ !== "undefined" && window.$(form).valid) {
      const ok = window.$(form).valid();
      const validator = window.$(form).data("validator");
      if (!ok && validator && validator.errorList && validator.errorList.length) {
        for (const err of validator.errorList) {
          const name = err.element ? err.element.id || err.element.name || "field" : "field";
          out.push(`${name}: ${err.message}`);
        }
      }
    }
    form.querySelectorAll("[data-val-required]").forEach((el) => {
      if (el.type === "hidden") return;
      const id = el.id || el.name || "field";
      if (el.type === "radio") {
        const checked = form.querySelector(`input[name="${el.name}"]:checked`);
        if (!checked && !out.some((m) => m.startsWith(el.name))) {
          out.push(`${el.name}: wajib dipilih`);
        }
        return;
      }
      const val = typeof window.$ !== "undefined" ? window.$(el).val() : el.value;
      const isEmpty = !val || (Array.isArray(val) && val.length === 0) || (typeof val === "string" && !val.trim());
      if (isEmpty && !out.some((m) => m.startsWith(id))) {
        out.push(`${id}: wajib diisi`);
      }
    });
  } catch (_) {}

  if (out.length > 0) {
    return { clicked: false, errors: out };
  }

  const selectors = [
    "#main_form button[type='submit']",
    "form[action*='TambahNonKompetisi'] button[type='submit']",
    "#main_form input[type='submit']",
  ];
  let submitBtn = null;
  for (const sel of selectors) {
    for (const btn of Array.from(document.querySelectorAll(sel))) {
      if (btn.offsetParent !== null) {
        submitBtn = btn;
        break;
      }
    }
    if (submitBtn) break;
  }

  if (!submitBtn) {
    return { clicked: false, errors: ["Tombol 'Simpan Draft' di #main_form tidak ditemukan"] };
  }

  submitBtn.scrollIntoView({ block: "center" });
  window.__ipbPreSubmit = true;
  submitBtn.click();
  return { clicked: true, errors: [] };
}

export function checkActivityPageStateInPage() {
  const url = String(window.location.href || "");
  const ready = document.readyState === "complete";
  const reloaded = !window.__ipbPreSubmit;

  let swalState = "none";
  let swalMsg = "";
  const popup = document.querySelector(".swal2-popup");
  if (popup && popup.offsetParent !== null) {
    const title = (popup.querySelector(".swal2-title")?.innerText || "").trim();
    const content = (popup.querySelector(".swal2-html-container, .swal2-content")?.innerText || "").trim();
    swalMsg = [title, content].filter(Boolean).join(" - ");
    if (popup.querySelector(".swal2-loading") || /loading|mohon tunggu/i.test(swalMsg)) {
      swalState = "loading";
    } else if (
      popup.querySelector(".swal2-error, .swal2-icon-error, .swal2-warning") ||
      /(gagal|error|salah|tidak valid|melebihi|duplikat|sudah ada|wajib)/i.test(swalMsg)
    ) {
      swalState = "error";
    } else if (popup.querySelector(".swal2-success, .swal2-icon-success") || /(berhasil|sukses|tersimpan)/i.test(swalMsg)) {
      swalState = "success";
    }
  }

  const errs = [];
  const root = document.querySelector("#main_form") || document.body;
  root.querySelectorAll(".field-validation-error, .validation-summary-errors li, label.error, .alert-danger").forEach((el) => {
    if (el.classList.contains("field-validation-valid")) return;
    if (el.offsetParent !== null) {
      const t = (el.innerText || "").trim();
      if (t && t !== "*" && !errs.includes(t)) errs.push(t);
    }
  });

  return { url, ready, reloaded, swalState, swalMsg, validationErrors: errs };
}

export function readExistingLogbookEntriesInPage() {
  const hasTambahButton = !!(
    document.querySelector("a.btn-tool span.fa-plus, a.btn-tool i.fa-plus") ||
    Array.from(document.querySelectorAll("a")).some((a) => {
      const oc = a.getAttribute("onclick") || "";
      return oc.includes("Tambah") && oc.includes("aktivitasId");
    })
  );

  const cellTexts = [];
  const rows = Array.from(document.querySelectorAll("table tbody tr, .table tbody tr"));
  for (const row of rows) {
    const cells = Array.from(row.querySelectorAll("td"));
    for (const colIdx of [0, 1, 2]) {
      if (cells.length > colIdx) {
        const txt = (cells[colIdx].innerText || "").trim();
        if (txt) cellTexts.push(txt);
      }
    }
  }
  return { hasTambahButton, cellTexts, url: window.location.href };
}

export async function openAndFillLogbookModalInPage(entry, isLuringValue, filePayload, shouldHighlightFile) {
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

  const dismissSwal = () => {
    const btn = document.querySelector(".swal2-confirm, .swal2-close");
    if (btn && btn.offsetParent !== null) btn.click();
    document.querySelectorAll(".swal2-container").forEach((el) => el.remove());
    document.body.classList.remove("swal2-shown", "swal2-height-auto");
  };

  const closeModal = () => {
    const btn = document.querySelector('.modal.show button.close, .modal.in button.close, button[data-dismiss="modal"]');
    if (btn) btn.click();
  };

  dismissSwal();

  // Pastikan modal lama tertutup dulu
  const oldK = document.getElementById("Keterangan");
  if (oldK && oldK.offsetParent !== null) {
    closeModal();
    const closeDeadline = Date.now() + 4000;
    while (Date.now() < closeDeadline) {
      const k = document.getElementById("Keterangan");
      if (!k || k.offsetParent === null) break;
      await sleep(120);
    }
  }

  const prevK = document.getElementById("Keterangan");
  if (prevK) prevK.dataset.ipbOldModal = "1";

  // Klik tombol + Tambah
  let tambahClicked = false;
  const plusBtn = Array.from(document.querySelectorAll("a.btn-tool")).find(
    (a) => a.querySelector("span.fa-plus, i.fa-plus") !== null
  );
  if (plusBtn) {
    plusBtn.click();
    tambahClicked = true;
  } else {
    for (const a of Array.from(document.querySelectorAll("a"))) {
      const oc = a.getAttribute("onclick") || "";
      if (oc.includes("Tambah") && oc.includes("aktivitasId")) {
        a.click();
        tambahClicked = true;
        break;
      }
    }
  }
  if (!tambahClicked) {
    return { ok: false, error: "Tombol '+ Tambah' logbook tidak ditemukan (aktivitas mungkin sudah difinalisasi)" };
  }

  // Tunggu modal baru benar-benar terbuka
  const openDeadline = Date.now() + 10000;
  let modalReady = false;
  while (Date.now() < openDeadline) {
    const k = document.getElementById("Keterangan");
    const l = document.getElementById("Lokasi");
    if (k && l && k.dataset.ipbOldModal !== "1" && k.offsetParent !== null && l.offsetParent !== null) {
      modalReady = true;
      break;
    }
    await sleep(150);
  }
  if (!modalReady) {
    const k = document.getElementById("Keterangan");
    if (!k || k.offsetParent === null) {
      return { ok: false, error: "Modal Tambah Logbook tidak terbuka dalam 10 detik" };
    }
  }
  await sleep(180);
  dismissSwal();

  // 1. Tanggal (#Waktu)
  const waktuEl = document.getElementById("Waktu");
  if (waktuEl && entry.tanggal) {
    try {
      if (typeof window.$ !== "undefined" && typeof window.moment !== "undefined") {
        const dtp = window.$(waktuEl).data("DateTimePicker");
        if (dtp) dtp.date(window.moment(entry.tanggal, "DD/MM/YYYY"));
      }
    } catch (_) {}
    if (!waktuEl.value || waktuEl.value.trim() !== entry.tanggal) {
      waktuEl.value = entry.tanggal;
      waktuEl.dispatchEvent(new Event("input", { bubbles: true }));
      waktuEl.dispatchEvent(new Event("change", { bubbles: true }));
      if (typeof window.$ !== "undefined") window.$(waktuEl).trigger("change");
    }
  }

  // 2. Jam Mulai (#Tmw) & Jam Selesai (#Tsw)
  try {
    if (typeof window.$ !== "undefined") {
      try {
        window.$("#Tsw").datetimepicker("options", { minDate: false });
        window.$("#Tmw").datetimepicker("options", { maxDate: false });
      } catch (_) {}
      if (entry.jamMulai) {
        try {
          window.$("#Tmw").data("DateTimePicker").date(window.moment(entry.jamMulai, "HH:mm"));
        } catch (_) {
          window.$("#Tmw").val(entry.jamMulai).trigger("change");
        }
      }
      if (entry.jamSelesai) {
        try {
          window.$("#Tsw").data("DateTimePicker").date(window.moment(entry.jamSelesai, "HH:mm"));
        } catch (_) {
          window.$("#Tsw").val(entry.jamSelesai).trigger("change");
        }
      }
    }
  } catch (_) {}

  // 3. Jenis Kegiatan (#JenisLogbookKegiatanKampusMerdekaId)
  const jenisSel = document.getElementById("JenisLogbookKegiatanKampusMerdekaId");
  if (jenisSel && entry.jenisKegiatan) {
    const target = entry.jenisKegiatan.trim().toLowerCase();
    let chosen = null;
    for (const opt of jenisSel.options) {
      if (opt.value && (opt.text || "").trim().toLowerCase() === target) {
        chosen = opt;
        break;
      }
    }
    if (!chosen) {
      for (const opt of jenisSel.options) {
        if (opt.value && (opt.text || "").trim().toLowerCase().includes(target)) {
          chosen = opt;
          break;
        }
      }
    }
    if (chosen) {
      if (typeof window.$ !== "undefined") {
        window.$(jenisSel).val(chosen.value).trigger("change");
      } else {
        jenisSel.value = chosen.value;
        jenisSel.dispatchEvent(new Event("change", { bubbles: true }));
      }
    }
  }

  // 4. Deskripsi (#Keterangan) — wajib & terverifikasi
  const ketEl = document.getElementById("Keterangan");
  if (ketEl && entry.deskripsi) {
    ketEl.value = entry.deskripsi;
    ketEl.dispatchEvent(new Event("input", { bubbles: true }));
    ketEl.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof window.$ !== "undefined") window.$(ketEl).trigger("input").trigger("change");
    if ((ketEl.value || "").trim() !== entry.deskripsi.trim()) {
      return { ok: false, error: "Field Keterangan gagal diisi" };
    }
  }

  // 5. Lokasi (#Lokasi) — wajib & terverifikasi
  const lokEl = document.getElementById("Lokasi");
  if (lokEl && entry.tempatPelaksanaan) {
    lokEl.value = entry.tempatPelaksanaan;
    lokEl.dispatchEvent(new Event("input", { bubbles: true }));
    lokEl.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof window.$ !== "undefined") window.$(lokEl).trigger("input").trigger("change");
    if ((lokEl.value || "").trim() !== entry.tempatPelaksanaan.trim()) {
      return { ok: false, error: "Field Lokasi gagal diisi" };
    }
  }

  // 6. Radio Tipe Penyelenggaraan (IsLuring)
  for (const r of Array.from(document.querySelectorAll('input[type="radio"][name="IsLuring"]'))) {
    if ((r.value || "") === isLuringValue) {
      r.checked = true;
      r.dispatchEvent(new Event("click", { bubbles: true }));
      r.dispatchEvent(new Event("change", { bubbles: true }));
      if (typeof window.$ !== "undefined") {
        window.$(r).prop("checked", true).trigger("click").trigger("change");
      }
      break;
    }
  }

  // 7. Centang semua dosen pembimbing
  document.querySelectorAll("input[name*='ListDosenPembimbing'][type='checkbox']").forEach((cb) => {
    if (cb.offsetParent !== null && !cb.checked) cb.click();
  });

  // 8. Upload foto (#File) via DataTransfer atau sorot kuning untuk upload manual
  let hasFileSelected = false;
  const fileEl = document.getElementById("File");
  if (fileEl && filePayload && filePayload.base64) {
    const bin = atob(filePayload.base64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
    const file = new File([bytes], filePayload.name || "dokumentasi.jpg", {
      type: filePayload.type || "image/jpeg",
    });
    const dt = new DataTransfer();
    dt.items.add(file);
    fileEl.files = dt.files;
    fileEl.dispatchEvent(new Event("change", { bubbles: true }));
    if (typeof window.$ !== "undefined") window.$(fileEl).trigger("change");
    hasFileSelected = !!(fileEl.files && fileEl.files.length > 0);
  } else if (fileEl && shouldHighlightFile) {
    fileEl.scrollIntoView({ behavior: "smooth", block: "center" });
    const box = fileEl.closest(".form-group") || fileEl;
    box.style.outline = "3px solid #f59e0b";
    box.style.backgroundColor = "#fef3c7";
    box.style.padding = "8px";
    box.style.borderRadius = "6px";
  }

  return { ok: true, hasFileSelected };
}

export function clickSubmitLogbookModalInPage() {
  const k = document.getElementById("Keterangan");
  if (!k || k.offsetParent === null) {
    return { clicked: false, alreadyClosed: true };
  }

  const selectors = [
    ".modal.show input[type='submit']",
    ".modal.in input[type='submit']",
    ".modal.show button[type='submit']",
    ".modal.in button[type='submit']",
    "input.btn-primary.btn-flat",
    ".modal button.btn-primary",
  ];
  let btn = null;
  for (const sel of selectors) {
    for (const el of Array.from(document.querySelectorAll(sel))) {
      if (el.offsetParent !== null) {
        btn = el;
        break;
      }
    }
    if (btn) break;
  }
  if (!btn) return { clicked: false, alreadyClosed: false, error: "Tombol Simpan di modal tidak ditemukan" };

  btn.click();
  return { clicked: true, alreadyClosed: false };
}

export function checkLogbookModalStateInPage(dismissSuccessSwal = false) {
  const k = document.getElementById("Keterangan");
  const modalOpen = !!(k && k.offsetParent !== null);

  let swalState = "none";
  let swalMsg = "";
  const popup = document.querySelector(".swal2-popup");
  if (popup && popup.offsetParent !== null) {
    const title = (popup.querySelector(".swal2-title")?.innerText || "").trim();
    const content = (popup.querySelector(".swal2-html-container, .swal2-content")?.innerText || "").trim();
    swalMsg = [title, content].filter(Boolean).join(" - ");
    if (popup.querySelector(".swal2-loading") || /loading|mohon tunggu/i.test(swalMsg)) {
      swalState = "loading";
    } else if (
      popup.querySelector(".swal2-error, .swal2-icon-error, .swal2-warning") ||
      /(gagal|error|salah|tidak valid|melebihi|duplikat|sudah ada|wajib)/i.test(swalMsg)
    ) {
      swalState = "error";
    } else if (popup.querySelector(".swal2-success, .swal2-icon-success") || /(berhasil|sukses|tersimpan)/i.test(swalMsg)) {
      swalState = "success";
      if (dismissSuccessSwal) {
        const btn = document.querySelector(".swal2-confirm, .swal2-close");
        if (btn && btn.offsetParent !== null) btn.click();
        document.querySelectorAll(".swal2-container").forEach((el) => el.remove());
        document.body.classList.remove("swal2-shown", "swal2-height-auto");
      }
    }
  }

  const errs = [];
  if (modalOpen) {
    const modalRoot = document.querySelector(".modal.show, .modal.in, .modal") || document;
    modalRoot.querySelectorAll(".field-validation-error, .validation-summary-errors li, label.error, .alert-danger").forEach((el) => {
      if (el.classList.contains("field-validation-valid")) return;
      if (el.offsetParent !== null) {
        const t = (el.innerText || "").trim();
        if (t && t !== "*" && !errs.includes(t)) errs.push(t);
      }
    });
  }

  return { modalOpen, swalState, swalMsg, validationErrors: errs };
}

export function closeLogbookModalInPage() {
  const swBtn = document.querySelector(".swal2-confirm, .swal2-close");
  if (swBtn && swBtn.offsetParent !== null) swBtn.click();
  document.querySelectorAll(".swal2-container").forEach((el) => el.remove());
  document.body.classList.remove("swal2-shown", "swal2-height-auto");

  const closeBtn = document.querySelector('.modal.show button.close, .modal.in button.close, button[data-dismiss="modal"]');
  if (closeBtn) closeBtn.click();
  return true;
}
