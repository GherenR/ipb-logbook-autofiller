/**
 * sidepanel/sidepanel.js
 * Controller Side Panel + Orchestrator Automasi Student Portal IPB (Manifest V3).
 */

import {
  ACTIVITY_CONFIG as MENTOR_7H_CONFIG,
  LOGBOOK_ENTRIES as MENTOR_7H_ENTRIES,
  PORTAL_URLS,
} from "../data/mentor_7habits.js";
import {
  MPKMB_PJK_ACTIVITY_CONFIG,
  MPKMB_PJK_LOGBOOK_ENTRIES,
} from "../data/mpkmb_pjk.js";
import { clearAllFileRecords, deleteFileRecord, getAllFileRecords, saveFileRecord } from "../lib/idb.js";
import { fetchBundledAssetPayload, processUserFile } from "../lib/image_utils.js";
import {
  computeTotalHours,
  detectIsLuringValue,
  extractExistingLogbookKeys,
  formatFileSize,
  formatTime,
  getPersonalSlots,
  isAktivitasIndexUrl,
  matchActivityRowIndex,
  matchDroppedFileToSlot,
} from "../lib/logic.js";
import {
  attachFileToInputInPage,
  checkActivityPageStateInPage,
  checkFileInputSelectedInPage,
  checkLogbookModalStateInPage,
  checkPortalSessionInPage,
  clickSubmitActivityInPage,
  clickSubmitLogbookModalInPage,
  closeLogbookModalInPage,
  extractLogbookFromDetailInPage,
  fillActivityFormInPage,
  highlightFileInputInPage,
  openAndFillLogbookModalInPage,
  readAktivitasTableInPage,
  readExistingLogbookEntriesInPage,
} from "../lib/portal_actions.js";

// ─── App State ────────────────────────────────────────────────────────────────

const state = {
  mode: "7habits", // "7habits" | "mpkmb_pjk"
  unitPjk: "1",
  pjkPembimbing: MPKMB_PJK_ACTIVITY_CONFIG.pembimbing_ipb || "Faturokhman",
  pjkJabatan: MPKMB_PJK_ACTIVITY_CONFIG.jabatan_text || "Anggota",
  certFallback: "manual",
  missingPhotoAction: "manual",
  slowMode: false,
  files: {}, // { cert?: FileRecord, cert_mpkmb_pjk?: FileRecord, [entry.id]?: FileRecord }
  isRunning: false,
  stopRequested: false,
  pendingPauseResolve: null,
  activeTabId: null,
};

function getActiveModeSpec() {
  if (state.mode === "mpkmb_pjk") {
    return {
      mode: "mpkmb_pjk",
      shortLabel: "MPKMB 63 (PJK)",
      certSlotKey: "cert_mpkmb_pjk",
      activityConfig: {
        ...MPKMB_PJK_ACTIVITY_CONFIG,
        pembimbing_ipb: (state.pjkPembimbing || "").trim() || MPKMB_PJK_ACTIVITY_CONFIG.pembimbing_ipb,
        jabatan_text: (state.pjkJabatan || "").trim() || MPKMB_PJK_ACTIVITY_CONFIG.jabatan_text,
      },
      entries: MPKMB_PJK_LOGBOOK_ENTRIES,
      sksLabel: "4 SKS",
      fallbackCertLabel: "PDF Notulen Day 6",
    };
  }
  return {
    mode: "7habits",
    shortLabel: "7 Habits 2026",
    certSlotKey: "cert",
    activityConfig: { ...MENTOR_7H_CONFIG },
    entries: MENTOR_7H_ENTRIES,
    sksLabel: "1 SKS",
    fallbackCertLabel: "foto Evaluasi",
  };
}

// ─── DOM Refs ─────────────────────────────────────────────────────────────────

const el = {
  headerMeta: document.getElementById("headerMeta"),
  modeButtons: document.getElementById("modeButtons"),
  portalStatusBar: document.getElementById("portalStatusBar"),
  portalStatusText: document.getElementById("portalStatusText"),
  btnOpenPortal: document.getElementById("btnOpenPortal"),
  btnRefreshPortal: document.getElementById("btnRefreshPortal"),

  pauseBanner: document.getElementById("pauseBanner"),
  pauseTitle: document.getElementById("pauseTitle"),
  pauseDesc: document.getElementById("pauseDesc"),
  pauseActions: document.getElementById("pauseActions"),

  progressCard: document.getElementById("progressCard"),
  progressCounter: document.getElementById("progressCounter"),
  progressFill: document.getElementById("progressFill"),
  summaryBanner: document.getElementById("summaryBanner"),
  logBox: document.getElementById("logBox"),

  unitSection: document.getElementById("unitSection"),
  unitButtons: document.getElementById("unitButtons"),
  unitPreviewBox: document.getElementById("unitPreviewBox"),
  unitPreviewImg: document.getElementById("unitPreviewImg"),
  unitPreviewTitle: document.getElementById("unitPreviewTitle"),
  unitPreviewSub: document.getElementById("unitPreviewSub"),
  unit5Notice: document.getElementById("unit5Notice"),

  pjkSettingsSection: document.getElementById("pjkSettingsSection"),
  inputPjkPembimbing: document.getElementById("inputPjkPembimbing"),
  selectPjkJabatan: document.getElementById("selectPjkJabatan"),

  certSectionTitle: document.getElementById("certSectionTitle"),
  certSectionDesc: document.getElementById("certSectionDesc"),
  certFallbackAutoLabel: document.getElementById("certFallbackAutoLabel"),
  certDropzone: document.getElementById("certDropzone"),
  certFileInput: document.getElementById("certFileInput"),
  certEmptyState: document.getElementById("certEmptyState"),
  certFilledState: document.getElementById("certFilledState"),
  certFileName: document.getElementById("certFileName"),
  certFileSize: document.getElementById("certFileSize"),
  btnRemoveCert: document.getElementById("btnRemoveCert"),
  certFallbackOptions: document.getElementById("certFallbackOptions"),

  pjkDocsSection: document.getElementById("pjkDocsSection"),
  pjkEntriesList: document.getElementById("pjkEntriesList"),

  personalSection: document.getElementById("personalSection"),
  personalHelperText: document.getElementById("personalHelperText"),
  personalReadyBadge: document.getElementById("personalReadyBadge"),
  bulkDropzone: document.getElementById("bulkDropzone"),
  bulkFileInput: document.getElementById("bulkFileInput"),
  bulkFeedback: document.getElementById("bulkFeedback"),
  personalSlotsList: document.getElementById("personalSlotsList"),
  missingPhotoOptions: document.getElementById("missingPhotoOptions"),

  chkSlowMode: document.getElementById("chkSlowMode"),
  btnClearFiles: document.getElementById("btnClearFiles"),

  idleActions: document.getElementById("idleActions"),
  runningActions: document.getElementById("runningActions"),
  btnDryRun: document.getElementById("btnDryRun"),
  btnRunLive: document.getElementById("btnRunLive"),
  btnStop: document.getElementById("btnStop"),
  footerCaption: document.getElementById("footerCaption"),
};

// ─── Utilities ────────────────────────────────────────────────────────────────

const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function stepDelay(baseMs) {
  return sleep(state.slowMode ? Math.round(baseMs * 1.9) : baseMs);
}

function nowTimeStr() {
  const d = new Date();
  return d.toTimeString().slice(0, 8);
}

function appendLog(msg, level = "info") {
  el.progressCard.classList.remove("hidden");
  const line = document.createElement("div");
  line.className = `log-line log-${level}`;
  const ts = document.createElement("span");
  ts.className = "log-time";
  ts.textContent = nowTimeStr();
  const body = document.createElement("span");
  body.className = "log-msg";
  body.textContent = msg;
  line.appendChild(ts);
  line.appendChild(body);
  el.logBox.appendChild(line);
  el.logBox.scrollTop = el.logBox.scrollHeight;
}

function setProgress(done, total) {
  const pct = total > 0 ? Math.min(100, Math.round((done / total) * 100)) : 0;
  el.progressCounter.textContent = `${done} dari ${total}`;
  el.progressFill.style.width = `${pct}%`;
}

async function execMain(tabId, func, args = []) {
  const res = await chrome.scripting.executeScript({
    target: { tabId },
    world: "MAIN",
    func,
    args,
  });
  return res?.[0]?.result;
}

async function getActiveTab() {
  const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
  return tab || null;
}

async function navigateAndWait(tabId, url, timeoutMs = 15000) {
  return new Promise((resolve, reject) => {
    let settled = false;
    const timer = setTimeout(() => {
      if (!settled) {
        settled = true;
        chrome.tabs.onUpdated.removeListener(onUpdated);
        resolve(false);
      }
    }, timeoutMs);

    const onUpdated = (updatedTabId, changeInfo) => {
      if (updatedTabId === tabId && changeInfo.status === "complete") {
        if (!settled) {
          settled = true;
          clearTimeout(timer);
          chrome.tabs.onUpdated.removeListener(onUpdated);
          resolve(true);
        }
      }
    };

    chrome.tabs.onUpdated.addListener(onUpdated);
    chrome.tabs.update(tabId, { url }).catch((err) => {
      if (!settled) {
        settled = true;
        clearTimeout(timer);
        chrome.tabs.onUpdated.removeListener(onUpdated);
        reject(err);
      }
    });
  });
}

function showPausePrompt(title, desc, buttons) {
  return new Promise((resolve) => {
    el.pauseTitle.textContent = title;
    el.pauseDesc.textContent = desc;
    el.pauseActions.innerHTML = "";

    const finish = (choice) => {
      state.pendingPauseResolve = null;
      el.pauseBanner.classList.add("hidden");
      resolve(choice);
    };

    state.pendingPauseResolve = finish;

    for (const b of buttons) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = `btn ${b.cls || "btn-outline"}`;
      btn.textContent = b.label;
      btn.addEventListener("click", () => finish(b.value));
      el.pauseActions.appendChild(btn);
    }

    el.pauseBanner.classList.remove("hidden");
    el.pauseBanner.scrollIntoView({ behavior: "smooth", block: "start" });
  });
}

// ─── Storage & Rendering ──────────────────────────────────────────────────────

async function savePrefs() {
  await chrome.storage.local.set({
    mode: state.mode,
    unitPjk: state.unitPjk,
    pjkPembimbing: state.pjkPembimbing,
    pjkJabatan: state.pjkJabatan,
    certFallback: state.certFallback,
    missingPhotoAction: state.missingPhotoAction,
    slowMode: state.slowMode,
  });
}

async function loadPrefsAndFiles() {
  const saved = await chrome.storage.local.get([
    "mode",
    "unitPjk",
    "pjkPembimbing",
    "pjkJabatan",
    "certFallback",
    "missingPhotoAction",
    "slowMode",
  ]);
  if (saved.mode === "7habits" || saved.mode === "mpkmb_pjk") state.mode = saved.mode;
  if (saved.unitPjk) state.unitPjk = String(saved.unitPjk);
  if (saved.pjkPembimbing) state.pjkPembimbing = String(saved.pjkPembimbing);
  if (saved.pjkJabatan) state.pjkJabatan = String(saved.pjkJabatan);
  if (saved.certFallback) state.certFallback = String(saved.certFallback);
  if (saved.missingPhotoAction) state.missingPhotoAction = String(saved.missingPhotoAction);
  if (typeof saved.slowMode === "boolean") state.slowMode = saved.slowMode;

  try {
    state.files = await getAllFileRecords();
  } catch (err) {
    console.warn("Gagal baca IndexedDB:", err);
    state.files = {};
  }
}

function renderModeSection() {
  const isPjk = state.mode === "mpkmb_pjk";
  const spec = getActiveModeSpec();
  const totalHours = computeTotalHours(spec.entries);

  for (const btn of el.modeButtons.querySelectorAll(".mode-opt")) {
    const active = btn.dataset.mode === state.mode;
    btn.classList.toggle("active", active);
    btn.setAttribute("aria-selected", String(active));
  }

  el.headerMeta.textContent = `Semester Genap 2025/2026 — ${spec.entries.length} entri, ${totalHours} jam (${spec.sksLabel})`;

  el.unitSection.classList.toggle("hidden", isPjk);
  el.personalSection.classList.toggle("hidden", isPjk);
  el.pjkSettingsSection.classList.toggle("hidden", !isPjk);
  el.pjkDocsSection.classList.toggle("hidden", !isPjk);

  el.inputPjkPembimbing.value = state.pjkPembimbing;
  el.selectPjkJabatan.value = state.pjkJabatan;

  if (isPjk) {
    el.footerCaption.innerHTML =
      "Aman: hanya simpan <strong>Draft</strong> (tidak klik Finalisasi) &amp; tidak tertukar dengan MPKMB Peserta.";
  } else {
    el.footerCaption.innerHTML =
      "Aman: hanya simpan <strong>Draft</strong> (tidak klik Finalisasi) &amp; tidak menimpa 7 Habits 2025.";
  }
}

function renderPjkEntriesList() {
  if (el.pjkEntriesList.childElementCount > 0) return;
  for (const entry of MPKMB_PJK_LOGBOOK_ENTRIES) {
    const row = document.createElement("div");
    row.className = "entry-row entry-done";
    row.style.cursor = "default";

    const lead = document.createElement("div");
    lead.className = "entry-lead";
    const tag = document.createElement("span");
    tag.className = "entry-pdf-tag";
    tag.textContent = "PDF";
    lead.appendChild(tag);

    const main = document.createElement("div");
    main.className = "entry-main";
    const nameEl = document.createElement("div");
    nameEl.className = "entry-name";
    nameEl.textContent = `${entry.rowNo}. ${entry.labelSingkat}`;
    const sub = document.createElement("div");
    sub.className = "entry-sub";
    sub.textContent = `${shortIndoDate(entry.tanggal)} • ${entry.jamMulai}–${entry.jamSelesai} • ${entry.tempatPelaksanaan}`;
    main.appendChild(nameEl);
    main.appendChild(sub);

    row.appendChild(lead);
    row.appendChild(main);
    el.pjkEntriesList.appendChild(row);
  }
}

function renderUnitSection() {
  for (const btn of el.unitButtons.querySelectorAll(".unit-opt")) {
    btn.classList.toggle("active", btn.dataset.unit === state.unitPjk);
  }

  const mappedAsset = MENTOR_7H_CONFIG.unit_photo_map[state.unitPjk];
  if (mappedAsset) {
    el.unitPreviewBox.classList.remove("hidden");
    el.unit5Notice.classList.add("hidden");
    el.unitPreviewImg.src = chrome.runtime.getURL(mappedAsset);
    el.unitPreviewTitle.textContent = `Foto Unit ${state.unitPjk} siap otomatis`;
    el.unitPreviewSub.textContent = "Foto Pencerdasan #1 & Evaluasi AHN juga sudah otomatis.";
  } else {
    el.unitPreviewBox.classList.add("hidden");
    el.unit5Notice.classList.remove("hidden");
  }
}

function renderCertSection() {
  const spec = getActiveModeSpec();
  const isPjk = spec.mode === "mpkmb_pjk";
  const cert = state.files[spec.certSlotKey];

  el.certSectionTitle.textContent = isPjk
    ? "2. Sertifikat atau SK Kepanitiaan MPKMB 63"
    : "2. Sertifikat atau SK Mentor";
  el.certSectionDesc.innerHTML = isPjk
    ? "Cuma dipakai jika aktivitas <strong>MPKMB 63 (PJK)</strong> belum pernah kamu buat di portal."
    : "Cuma dipakai jika aktivitas <strong>7 Habits 2026</strong> belum pernah kamu buat di portal.";
  el.certFallbackAutoLabel.textContent = `Pakai ${spec.fallbackCertLabel} dulu sementara (bisa diganti nanti)`;

  el.certDropzone.classList.toggle("cert-filled", Boolean(cert));
  if (cert) {
    el.certEmptyState.classList.add("hidden");
    el.certFilledState.classList.remove("hidden");
    el.certFallbackOptions.classList.add("hidden");
    el.certFileName.textContent = cert.name;
    el.certFileSize.textContent = cert.compressed
      ? `${formatFileSize(cert.size)} (dikompres dari ${formatFileSize(cert.originalSize)})`
      : formatFileSize(cert.size);
  } else {
    el.certEmptyState.classList.remove("hidden");
    el.certFilledState.classList.add("hidden");
    el.certFallbackOptions.classList.remove("hidden");
  }

  for (const r of document.querySelectorAll('input[name="certFallback"]')) {
    r.checked = r.value === state.certFallback;
  }
}

const SHORT_MONTHS = {
  "01": "Jan",
  "02": "Feb",
  "03": "Mar",
  "04": "Apr",
  "05": "Mei",
  "06": "Jun",
  "07": "Jul",
  "08": "Agu",
  "09": "Sep",
  "10": "Okt",
  "11": "Nov",
  "12": "Des",
};

function shortIndoDate(ddmmyyyy) {
  const [dd, mm] = String(ddmmyyyy || "").split("/");
  return dd && mm ? `${dd} ${SHORT_MONTHS[mm] || mm}` : ddmmyyyy;
}

function splitLabelAndLoc(labelSingkat) {
  const m = String(labelSingkat || "").match(/^(.+?)\s*\((.+)\)$/);
  if (!m) return { name: labelSingkat, loc: "" };
  return { name: m[1].trim(), loc: m[2].trim() };
}

function renderPersonalSlots() {
  const slots = getPersonalSlots(MENTOR_7H_ENTRIES, state.unitPjk);
  let filledCount = 0;
  el.personalSlotsList.innerHTML = "";

  el.personalHelperText.innerHTML =
    state.unitPjk === "5"
      ? "Klik <strong>Pilih foto</strong> di tiap sesi (termasuk Pencerdasan #2 Unit 5). Bebas nama file, foto besar otomatis dikompres."
      : "Foto Pencerdasan &amp; Evaluasi sudah otomatis. Tinggal klik <strong>Pilih foto</strong> di 6 sesi ini (bebas nama file).";

  for (const entry of slots) {
    const fileRec = state.files[entry.id];
    if (fileRec) filledCount++;

    const row = document.createElement("div");
    row.className = `entry-row ${fileRec ? "entry-done" : ""}`;

    const hiddenInput = document.createElement("input");
    hiddenInput.type = "file";
    hiddenInput.accept = ".jpg,.jpeg,.png,.webp,.pdf";
    hiddenInput.className = "hidden";
    hiddenInput.addEventListener("change", async () => {
      const f = hiddenInput.files?.[0];
      hiddenInput.value = "";
      if (f) await handleSingleSlotUpload(entry.id, f);
    });

    const lead = document.createElement("div");
    lead.className = "entry-lead";
    if (fileRec && fileRec.type.startsWith("image/")) {
      const img = document.createElement("img");
      img.className = "entry-thumb";
      img.src = `data:${fileRec.type};base64,${fileRec.base64}`;
      img.alt = entry.labelSingkat;
      lead.appendChild(img);
    } else if (fileRec) {
      const tag = document.createElement("span");
      tag.className = "entry-pdf-tag";
      tag.textContent = "PDF";
      lead.appendChild(tag);
    } else {
      const dt = document.createElement("span");
      dt.className = "entry-date";
      dt.textContent = shortIndoDate(entry.tanggal);
      lead.appendChild(dt);
    }

    const main = document.createElement("div");
    main.className = "entry-main";

    const { name, loc } = splitLabelAndLoc(entry.labelSingkat);
    const nameEl = document.createElement("div");
    nameEl.className = "entry-name";
    nameEl.textContent = name;

    const sub = document.createElement("div");
    if (fileRec) {
      sub.className = "entry-sub entry-sub-ok";
      sub.textContent = `Siap: ${fileRec.name} (${formatFileSize(fileRec.size)})`;
    } else {
      sub.className = "entry-sub";
      sub.textContent = loc ? `${loc}, ${entry.jamMulai}–${entry.jamSelesai}` : `${entry.jamMulai}–${entry.jamSelesai}`;
    }

    main.appendChild(nameEl);
    main.appendChild(sub);

    const actions = document.createElement("div");
    actions.className = "entry-actions";

    const pickBtn = document.createElement("span");
    pickBtn.className = "row-btn row-btn-pick";
    pickBtn.textContent = fileRec ? "Ganti" : "Pilih foto";
    actions.appendChild(pickBtn);

    if (fileRec) {
      const rmBtn = document.createElement("button");
      rmBtn.type = "button";
      rmBtn.className = "row-btn row-btn-danger";
      rmBtn.textContent = "Hapus";
      rmBtn.addEventListener("click", async (ev) => {
        ev.stopPropagation();
        await deleteFileRecord(entry.id);
        delete state.files[entry.id];
        renderPersonalSlots();
      });
      actions.appendChild(rmBtn);
    }

    row.addEventListener("click", () => hiddenInput.click());
    row.appendChild(hiddenInput);
    row.appendChild(lead);
    row.appendChild(main);
    row.appendChild(actions);
    el.personalSlotsList.appendChild(row);
  }

  el.personalReadyBadge.textContent = `${filledCount}/${slots.length} siap`;
  el.personalReadyBadge.className = `mono-count ${filledCount === slots.length ? "count-done" : ""}`;

  // Tampilkan pilihan fallback hanya jika ada slot yang masih kosong
  el.missingPhotoOptions.classList.toggle("hidden", filledCount === slots.length);
  for (const r of document.querySelectorAll('input[name="missingPhotoAction"]')) {
    r.checked = r.value === state.missingPhotoAction;
  }
}

function renderAll() {
  renderModeSection();
  renderUnitSection();
  renderCertSection();
  renderPersonalSlots();
  renderPjkEntriesList();
  el.chkSlowMode.checked = state.slowMode;
}

// ─── File Upload Handlers ─────────────────────────────────────────────────────

async function handleSingleSlotUpload(slotKey, file) {
  try {
    const record = await processUserFile(file);
    await saveFileRecord(slotKey, record);
    state.files[slotKey] = record;
    renderCertSection();
    renderPersonalSlots();
  } catch (err) {
    alert(`Gagal memproses ${file.name}: ${err.message}`);
  }
}

async function handleBulkUpload(fileList) {
  const files = Array.from(fileList || []);
  if (!files.length) return;

  let matched = 0;
  const unmatchedNames = [];

  const spec = getActiveModeSpec();
  for (const f of files) {
    let slotKey = matchDroppedFileToSlot(f.name, MENTOR_7H_ENTRIES, state.unitPjk);
    if (slotKey === "cert") slotKey = spec.certSlotKey;
    if (!slotKey) {
      unmatchedNames.push(f.name);
      continue;
    }
    try {
      const record = await processUserFile(f);
      await saveFileRecord(slotKey, record);
      state.files[slotKey] = record;
      matched++;
    } catch (err) {
      unmatchedNames.push(`${f.name} (${err.message})`);
    }
  }

  renderCertSection();
  renderPersonalSlots();

  let msg = `${matched} file dipasangkan otomatis.`;
  if (unmatchedNames.length) {
    msg += ` ${unmatchedNames.length} file tidak dikenali (${unmatchedNames
      .slice(0, 3)
      .join(", ")}${unmatchedNames.length > 3 ? ", ..." : ""}) — klik Pilih pada baris sesinya.`;
  }
  el.bulkFeedback.textContent = msg;
  el.bulkFeedback.classList.remove("hidden");
}

// ─── Portal Connection Check ──────────────────────────────────────────────────

async function refreshPortalStatus() {
  try {
    const tab = await getActiveTab();
    state.activeTabId = tab?.id ?? null;
    const url = String(tab?.url || "");

    if (!tab || !url.toLowerCase().includes("studentportal.ipb.ac.id")) {
      el.portalStatusBar.className = "portal-bar portal-bar-warn";
      el.portalStatusText.textContent = "Buka & login ke Student Portal IPB dulu";
      el.btnOpenPortal.classList.remove("hidden");
      return { ok: false, tabId: tab?.id ?? null };
    }

    const session = await execMain(tab.id, checkPortalSessionInPage);
    if (session?.isLoggedIn) {
      el.portalStatusBar.className = "portal-bar portal-bar-ready";
      el.portalStatusText.textContent = session.userName
        ? `Siap dipakai — akun ${session.userName}`
        : "Siap dipakai — terhubung ke Student Portal IPB";
      el.btnOpenPortal.classList.add("hidden");
      return { ok: true, tabId: tab.id, session };
    }

    el.portalStatusBar.className = "portal-bar portal-bar-warn";
    el.portalStatusText.textContent = "Login dulu di halaman Student Portal sebelah";
    el.btnOpenPortal.classList.add("hidden");
    return { ok: false, tabId: tab.id, session };
  } catch (err) {
    el.portalStatusBar.className = "portal-bar portal-bar-warn";
    el.portalStatusText.textContent = "Buka & login ke Student Portal IPB dulu";
    el.btnOpenPortal.classList.remove("hidden");
    return { ok: false, tabId: null };
  }
}

// ─── Automation Orchestrator ──────────────────────────────────────────────────

function setRunningUI(running) {
  state.isRunning = running;
  el.idleActions.classList.toggle("hidden", running);
  el.runningActions.classList.toggle("hidden", !running);
  for (const btn of el.modeButtons.querySelectorAll("button")) btn.disabled = running;
  for (const btn of el.unitButtons.querySelectorAll("button")) btn.disabled = running;
  el.inputPjkPembimbing.disabled = running;
  el.selectPjkJabatan.disabled = running;
  el.btnClearFiles.disabled = running;
}

async function resolveActivityLogbookUrl(tabId, runMode, spec) {
  const cfg = spec.activityConfig;
  appendLog("Membuka halaman daftar Aktivitas Kampus Merdeka...");
  await navigateAndWait(tabId, PORTAL_URLS.AKTIVITAS);
  await stepDelay(500);

  const tableData = await execMain(tabId, readAktivitasTableInPage);
  const allNames = [
    cfg.nama_kegiatan,
    ...cfg.nama_kegiatan_alternatif.filter((n) => n !== cfg.nama_kegiatan),
  ];

  const matchedIdx = matchActivityRowIndex(
    tableData?.rowsCells || [],
    allNames,
    cfg.tahun_semester_text,
    cfg.jabatan_text
  );

  if (matchedIdx !== null) {
    const links = tableData.rowLinks[matchedIdx] || {};
    if (links.logbookHref) {
      appendLog(`Aktivitas ${spec.shortLabel} (Semester Genap) sudah ada di portal!`, "ok");
      return links.logbookHref;
    }
    if (links.detailHref) {
      appendLog("Membuka halaman detail aktivitas untuk mencari tautan logbook...");
      await navigateAndWait(tabId, links.detailHref);
      await stepDelay(400);
      const fromDetail = await execMain(tabId, extractLogbookFromDetailInPage);
      if (fromDetail) return fromDetail;
    }
  }

  // Belum ada aktivitas -> buat otomatis!
  appendLog(`Aktivitas ${spec.shortLabel} (Semester Genap) belum ada — membuat baru otomatis...`);
  await navigateAndWait(tabId, PORTAL_URLS.TAMBAH_NON_KOMPETISI);
  await stepDelay(500);

  let certPayload = state.files[spec.certSlotKey] || null;
  if (!certPayload && state.certFallback === "auto") {
    certPayload = await fetchBundledAssetPayload(
      cfg.dokumen_pendukung_fallback_asset,
      cfg.dokumen_pendukung_fallback_filename
    );
  }

  const shouldHighlight = !certPayload && state.certFallback !== "auto";
  const fillRes = await execMain(tabId, fillActivityFormInPage, [
    cfg,
    certPayload,
    shouldHighlight,
  ]);

  if (!fillRes?.ok) {
    appendLog(`Gagal mengisi form Tambah Aktivitas: ${fillRes?.error || "tidak diketahui"}`, "err");
    return null;
  }

  appendLog(
    `Form aktivitas terisi (Soft Skills: ${fillRes.softSkillsCount}, Jabatan: ${cfg.jabatan_text}, Pembimbing: ${
      fillRes.pembimbingText || "cek portal"
    }).`,
    "ok"
  );
  if (fillRes.warnings?.length) {
    for (const w of fillRes.warnings) appendLog(`Catatan form: ${w}`, "warn");
  }

  if (runMode !== "live") {
    appendLog("[DRY RUN] Form Tambah Aktivitas terisi lengkap (tidak di-submit).", "warn");
    return "DRY_RUN_DONE";
  }

  // Jika mode manual sertifikat & belum terpilih, pause interaktif lewat Side Panel!
  let alreadySubmittedByUser = false;
  if (!fillRes.hasCertSelected) {
    while (!state.stopRequested) {
      await execMain(tabId, highlightFileInputInPage, ["ListDokumenPendukung_0__File"]);
      const decision = await showPausePrompt(
        `Pilih File Sertifikat / SK — ${spec.shortLabel}`,
        `Seluruh field aktivitas sudah diisi! Klik 'Choose File' di kotak kuning pada halaman portal untuk memilih Sertifikat/SK, lalu klik tombol Lanjutkan di bawah (atau pakai ${spec.fallbackCertLabel} sementara).`,
        [
          { label: "Sudah pilih, simpan Draft", value: "ready", cls: "btn-ink" },
          { label: "Pakai file sementara", value: "auto", cls: "btn-amber" },
          { label: "Batal", value: "cancel", cls: "btn-outline" },
        ]
      );

      if (decision === "cancel" || state.stopRequested) return null;

      const tabNow = await chrome.tabs.get(tabId);
      if (!String(tabNow.url || "").toLowerCase().includes("tambahnonkompetisi")) {
        appendLog("Form aktivitas sudah tersimpan langsung oleh pengguna!", "ok");
        alreadySubmittedByUser = true;
        break;
      }

      if (decision === "auto") {
        const fallbackPayload = await fetchBundledAssetPayload(
          cfg.dokumen_pendukung_fallback_asset,
          cfg.dokumen_pendukung_fallback_filename
        );
        await execMain(tabId, attachFileToInputInPage, ["ListDokumenPendukung_0__File", fallbackPayload]);
        appendLog(`${spec.fallbackCertLabel} sementara dilampirkan sebagai Dokumen Pendukung Draft.`, "info");
        break;
      }

      const chk = await execMain(tabId, checkFileInputSelectedInPage, ["ListDokumenPendukung_0__File"]);
      if (chk?.selected) {
        appendLog(`File sertifikat/SK terdeteksi: ${chk.fileName}`, "ok");
        break;
      }
      appendLog("File sertifikat/SK belum terlihat dipilih di portal — coba pilih dulu atau klik 'Pakai file sementara'.", "warn");
    }
  }

  if (state.stopRequested) return null;

  if (!alreadySubmittedByUser) {
    const clickRes = await execMain(tabId, clickSubmitActivityInPage);
    if (!clickRes?.clicked) {
      const errDetail = (clickRes?.errors || []).join("; ") || "Field wajib belum lengkap";
      appendLog(`Validasi form aktivitas: ${errDetail}`, "warn");
      const rec = await showPausePrompt(
        "Cek Field Merah pada Form Aktivitas",
        `Portal melaporkan: ${errDetail}. Lengkapi field merah di Chrome lalu klik 'Simpan Draft' di portal, kemudian klik Lanjutkan di bawah.`,
        [
          { label: "Sudah simpan Draft, lanjut", value: "continue", cls: "btn-ink" },
          { label: "Batal", value: "cancel", cls: "btn-outline" },
        ]
      );
      if (rec !== "continue") return null;
    } else {
      appendLog("Tombol 'Simpan Draft' diklik, menunggu respon Student Portal...");
      const deadline = Date.now() + 20000;
      let savedOk = false;
      let errMsg = "";

      await sleep(700);
      while (Date.now() < deadline && !state.stopRequested) {
        const tabNow = await chrome.tabs.get(tabId);
        const curUrl = String(tabNow.url || "").toLowerCase();
        if (!curUrl.includes("tambahnonkompetisi")) {
          if (tabNow.status === "complete") {
            savedOk = true;
            break;
          }
          await sleep(350);
          continue;
        }

        if (tabNow.status === "complete") {
          const st = await execMain(tabId, checkActivityPageStateInPage);
          if (st?.swalState === "error") {
            errMsg = st.swalMsg || "Portal menolak simpan aktivitas";
            break;
          }
          if (st?.swalState === "success") {
            savedOk = true;
            break;
          }
          if (st?.validationErrors?.length) {
            errMsg = st.validationErrors.join("; ");
            break;
          }
          if (st?.reloaded) {
            errMsg = "Portal kembali ke form Tambah Aktivitas (cek pesan merah di Chrome)";
            break;
          }
        }
        await sleep(350);
      }

      if (!savedOk && !state.stopRequested) {
        appendLog(`Simpan aktivitas perlu perhatian: ${errMsg || "Timeout"}`, "warn");
        const rec = await showPausePrompt(
          "Aktivitas Belum Tersimpan Otomatis",
          `${errMsg || "Halaman belum berpindah."} Lengkapi field merah di Chrome lalu klik 'Simpan Draft', kemudian tekan Lanjutkan di bawah.`,
          [
            { label: "Sudah simpan Draft, lanjut", value: "continue", cls: "btn-ink" },
            { label: "Batal", value: "cancel", cls: "btn-outline" },
          ]
        );
        if (rec !== "continue") return null;
      }
    }
  }

  // Cari URL logbook dari halaman saat ini atau reload halaman Index
  const tabAfter = await chrome.tabs.get(tabId);
  const urlAfter = String(tabAfter.url || "");
  if (urlAfter.toLowerCase().includes("logaktivitas") || urlAfter.toLowerCase().includes("logbook")) {
    appendLog("Aktivitas tersimpan & langsung berada di halaman Logbook!", "ok");
    return urlAfter;
  }
  if (urlAfter.toLowerCase().includes("detailnonkompetisi")) {
    const fromDetail = await execMain(tabId, extractLogbookFromDetailInPage);
    if (fromDetail) {
      appendLog("Aktivitas tersimpan! Membuka halaman Logbook...", "ok");
      return fromDetail;
    }
  }

  if (!isAktivitasIndexUrl(urlAfter)) {
    await navigateAndWait(tabId, PORTAL_URLS.AKTIVITAS);
    await stepDelay(500);
  }
  const freshTable = await execMain(tabId, readAktivitasTableInPage);
  const newIdx = matchActivityRowIndex(
    freshTable?.rowsCells || [],
    allNames,
    cfg.tahun_semester_text,
    cfg.jabatan_text
  );
  if (newIdx !== null) {
    const links = freshTable.rowLinks[newIdx] || {};
    if (links.logbookHref) return links.logbookHref;
    if (links.detailHref) {
      await navigateAndWait(tabId, links.detailHref);
      await stepDelay(400);
      const fromDetail = await execMain(tabId, extractLogbookFromDetailInPage);
      if (fromDetail) return fromDetail;
    }
  }

  appendLog("Aktivitas baru belum ditemukan di tabel portal. Coba jalankan ulang setelah Simpan Draft.", "err");
  return null;
}

async function resolvePhotoForEntry(entry) {
  if (entry.sumberDokumentasi === "bersama") {
    const payload = await fetchBundledAssetPayload(entry.bundledAsset, entry.defaultFilename);
    return { payload, effectiveSource: "bersama" };
  }

  if (entry.sumberDokumentasi === "unit") {
    // Jika user menaruh foto pribadi khusus untuk Pencerdasan #2, pakai itu dulu
    if (state.files[entry.id]) {
      return { payload: state.files[entry.id], effectiveSource: "pribadi" };
    }
    const mappedAsset = MENTOR_7H_CONFIG.unit_photo_map[state.unitPjk];
    if (mappedAsset) {
      const payload = await fetchBundledAssetPayload(mappedAsset, `02_pencerdasan_2_unit${state.unitPjk}.jpg`);
      return { payload, effectiveSource: "bersama" };
    }
    return { payload: null, effectiveSource: "pribadi" };
  }

  return { payload: state.files[entry.id] || null, effectiveSource: "pribadi" };
}

async function submitLogbookAndVerify(tabId, entry, runMode) {
  if (runMode !== "live") {
    await stepDelay(650);
    await execMain(tabId, closeLogbookModalInPage);
    return { ok: true, dryRun: true };
  }

  const clickRes = await execMain(tabId, clickSubmitLogbookModalInPage);
  if (clickRes?.alreadyClosed) {
    return { ok: true, manualSaved: true };
  }
  if (!clickRes?.clicked) {
    return { ok: false, error: clickRes?.error || "Gagal klik Simpan di modal" };
  }

  const deadline = Date.now() + 12000;
  while (Date.now() < deadline && !state.stopRequested) {
    const st = await execMain(tabId, checkLogbookModalStateInPage, [true]);
    if (!st) {
      await sleep(250);
      continue;
    }
    if (st.swalState === "error") {
      await execMain(tabId, closeLogbookModalInPage);
      return { ok: false, error: st.swalMsg || "Portal menolak entri logbook" };
    }
    if (st.swalState === "success") {
      // Tunggu modal tertutup rapi
      const closeDeadline = Date.now() + 4000;
      while (Date.now() < closeDeadline) {
        const s2 = await execMain(tabId, checkLogbookModalStateInPage, [false]);
        if (!s2?.modalOpen) break;
        await sleep(150);
      }
      return { ok: true, msg: st.swalMsg };
    }
    if (!st.modalOpen && st.swalState === "none") {
      return { ok: true };
    }
    if (st.swalState === "none" && st.modalOpen && st.validationErrors?.length) {
      await execMain(tabId, closeLogbookModalInPage);
      return { ok: false, error: st.validationErrors.join("; ") };
    }
    await sleep(250);
  }

  await execMain(tabId, closeLogbookModalInPage);
  return { ok: false, error: "Timeout verifikasi simpan entri logbook" };
}

async function runAutomation(runMode) {
  if (state.isRunning) return;

  const portal = await refreshPortalStatus();
  if (!portal.ok || !portal.tabId) {
    el.progressCard.classList.remove("hidden");
    appendLog("Buka studentportal.ipb.ac.id dan login dulu di tab aktif, lalu coba lagi.", "err");
    return;
  }

  const spec = getActiveModeSpec();
  const entries = spec.entries;
  const cfg = spec.activityConfig;

  const tabId = portal.tabId;
  state.stopRequested = false;
  setRunningUI(true);
  el.logBox.innerHTML = "";
  el.summaryBanner.classList.add("hidden");
  el.progressCard.classList.remove("hidden");
  setProgress(0, entries.length);

  const totalHours = computeTotalHours(entries);
  const modeDetail =
    spec.mode === "mpkmb_pjk"
      ? `${spec.shortLabel} (${cfg.jabatan_text})`
      : `${spec.shortLabel} — Unit ${state.unitPjk}`;
  appendLog(
    `Mulai ${runMode === "live" ? "LIVE (Simpan Draft)" : "DRY RUN (Simulasi)"} — ${modeDetail} • ${entries.length} entri (${totalHours} jam / ${spec.sksLabel}).`,
    "info"
  );

  try {
    const logbookUrl = await resolveActivityLogbookUrl(tabId, runMode, spec);
    if (state.stopRequested) {
      appendLog("Proses dihentikan oleh pengguna.", "warn");
      return;
    }
    if (logbookUrl === "DRY_RUN_DONE") {
      el.summaryBanner.className = "summary-line summary-ok";
      el.summaryBanner.textContent = "Simulasi form Tambah Aktivitas selesai (tidak di-submit).";
      el.summaryBanner.classList.remove("hidden");
      return;
    }
    if (!logbookUrl) return;

    appendLog("Membuka halaman Logbook...");
    await navigateAndWait(tabId, logbookUrl);
    await stepDelay(550);

    const existingInfo = await execMain(tabId, readExistingLogbookEntriesInPage);
    const existingKeys = extractExistingLogbookKeys(existingInfo?.cellTexts || []);
    const canAddLogbook = Boolean(existingInfo?.hasTambahButton);

    const dateCounts = {};
    for (const e of entries) {
      dateCounts[e.tanggal] = (dateCounts[e.tanggal] || 0) + 1;
    }

    let created = 0;
    let skipped = 0;
    let failed = 0;
    let lockedNotice = "";

    for (let idx = 0; idx < entries.length; idx++) {
      if (state.stopRequested) {
        appendLog("Dihentikan oleh pengguna.", "warn");
        break;
      }

      const entry = entries[idx];
      const jamKey = `${entry.tanggal}_${formatTime(entry.jamMulai)}`;
      const alreadyFilled =
        existingKeys.has(jamKey) || (existingKeys.has(entry.tanggal) && dateCounts[entry.tanggal] === 1);

      if (alreadyFilled) {
        appendLog(`[Skip] Baris ${entry.rowNo} (${entry.tanggal} ${entry.jamMulai}) sudah ada di portal.`, "info");
        skipped++;
        setProgress(idx + 1, entries.length);
        continue;
      }

      if (!canAddLogbook) {
        lockedNotice = `Aktivitas sudah difinalisasi/terkunci di portal (${skipped} entri sudah ada).`;
        appendLog(lockedNotice, "warn");
        break;
      }

      const { payload, effectiveSource } = await resolvePhotoForEntry(entry);
      const needsManualPause =
        effectiveSource === "pribadi" && !payload && state.missingPhotoAction === "manual";
      const isLuringVal = detectIsLuringValue(
        entry.tempatPelaksanaan,
        cfg.tipe_penyelenggaraan,
        entry.tipePenyelenggaraan
      );

      let entrySaved = false;
      for (let attempt = 1; attempt <= 2; attempt++) {
        if (state.stopRequested) break;
        if (attempt === 2) {
          appendLog(`[Retry] Mengulang Baris ${entry.rowNo} (${entry.labelSingkat})...`, "warn");
          await stepDelay(400);
        }

        appendLog(`Mengisi Baris ${entry.rowNo}: ${entry.tanggal} — ${entry.labelSingkat}...`);
        const fillRes = await execMain(tabId, openAndFillLogbookModalInPage, [
          entry,
          isLuringVal,
          payload,
          needsManualPause,
        ]);

        if (!fillRes?.ok) {
          appendLog(`Gagal isi modal Baris ${entry.rowNo}: ${fillRes?.error || "error"}`, "err");
          await execMain(tabId, closeLogbookModalInPage);
          continue;
        }

        // Jika butuh pilih foto pribadi manual di modal Chrome (mode LIVE)
        if (needsManualPause && runMode === "live") {
          let userCancelled = false;
          while (!state.stopRequested) {
            await execMain(tabId, highlightFileInputInPage, ["File"]);
            const dec = await showPausePrompt(
              `Pilih Foto Pribadi — Baris ${entry.rowNo} (${entry.tanggal})`,
              `Sesi: ${entry.labelSingkat} (${entry.jamMulai}–${entry.jamSelesai}). Klik 'Choose File' di kotak kuning pada modal Chrome, lalu klik Lanjutkan (atau Lewati Foto Ini).`,
              [
                { label: "Sudah pilih, simpan", value: "ready", cls: "btn-ink" },
                { label: "Lewati foto ini", value: "skip", cls: "btn-amber" },
                { label: "Hentikan", value: "stop", cls: "btn-outline" },
              ]
            );

            if (dec === "stop" || state.stopRequested) {
              userCancelled = true;
              state.stopRequested = true;
              break;
            }

            const modalSt = await execMain(tabId, checkLogbookModalStateInPage, [false]);
            if (!modalSt?.modalOpen) {
              appendLog(`Baris ${entry.rowNo} sudah disimpan langsung oleh pengguna di portal.`, "ok");
              break;
            }
            if (dec === "skip") {
              appendLog(`Foto Baris ${entry.rowNo} dilewati — simpan teks & jam saja.`, "info");
              break;
            }

            const chk = await execMain(tabId, checkFileInputSelectedInPage, ["File"]);
            if (chk?.selected) {
              appendLog(`Foto Baris ${entry.rowNo} terpilih: ${chk.fileName}`, "ok");
              break;
            }
            appendLog("File foto belum terlihat dipilih di Chrome — pilih dulu atau klik 'Lewati Foto Ini'.", "warn");
          }
          if (userCancelled) break;
        } else if (needsManualPause && runMode !== "live") {
          appendLog(`[DRY RUN] Baris ${entry.rowNo} akan pause & sorot #File saat mode LIVE.`, "warn");
        }

        const subRes = await submitLogbookAndVerify(tabId, entry, runMode);
        if (subRes.ok) {
          entrySaved = true;
          appendLog(
            runMode === "live"
              ? `✓ Baris ${entry.rowNo} (${entry.labelSingkat}) tersimpan!`
              : `✓ [DRY RUN] Baris ${entry.rowNo} (${entry.labelSingkat}) terisi valid.`,
            "ok"
          );
          break;
        } else {
          appendLog(`Baris ${entry.rowNo} ditolak/gagal: ${subRes.error}`, "err");
        }
      }

      if (entrySaved) {
        created++;
        existingKeys.add(jamKey);
      } else if (!state.stopRequested) {
        failed++;
      }

      setProgress(idx + 1, entries.length);
      if (idx < entries.length - 1 && !state.stopRequested) {
        await stepDelay(550);
      }
    }

    // Ringkasan Akhir
    if (lockedNotice) {
      el.summaryBanner.className = "summary-line summary-warn";
      el.summaryBanner.textContent = lockedNotice;
    } else if (failed === 0 && !state.stopRequested) {
      el.summaryBanner.className = "summary-line summary-ok";
      el.summaryBanner.textContent =
        runMode === "live"
          ? `Selesai. ${created} baru, ${skipped} sudah ada. Cek total ${totalHours} jam sebelum Finalisasi manual.`
          : `Simulasi selesai. ${created} dicek valid, ${skipped} sudah ada.`;
    } else {
      el.summaryBanner.className = "summary-line summary-warn";
      el.summaryBanner.textContent = `Selesai dengan catatan: ${created} berhasil, ${skipped} dilewati, ${failed} gagal.`;
    }
    el.summaryBanner.classList.remove("hidden");
  } catch (err) {
    appendLog(`Terjadi kesalahan: ${err?.message || err}`, "err");
  } finally {
    setRunningUI(false);
    el.pauseBanner.classList.add("hidden");
  }
}

// ─── Event Wiring ─────────────────────────────────────────────────────────────

function bindEvents() {
  el.btnRefreshPortal.addEventListener("click", () => refreshPortalStatus());
  el.btnOpenPortal.addEventListener("click", async () => {
    const tab = await getActiveTab();
    if (tab?.id) {
      await chrome.tabs.update(tab.id, { url: PORTAL_URLS.LOGIN });
    } else {
      await chrome.tabs.create({ url: PORTAL_URLS.LOGIN });
    }
  });

  // Mode switcher
  el.modeButtons.addEventListener("click", async (ev) => {
    const btn = ev.target.closest(".mode-opt");
    if (!btn || state.isRunning) return;
    const nextMode = btn.dataset.mode;
    if (nextMode !== "7habits" && nextMode !== "mpkmb_pjk") return;
    state.mode = nextMode;
    await savePrefs();
    renderModeSection();
    renderCertSection();
  });

  // PJK settings
  el.inputPjkPembimbing.addEventListener("change", async () => {
    state.pjkPembimbing = el.inputPjkPembimbing.value.trim() || MPKMB_PJK_ACTIVITY_CONFIG.pembimbing_ipb;
    await savePrefs();
  });
  el.selectPjkJabatan.addEventListener("change", async () => {
    state.pjkJabatan = el.selectPjkJabatan.value;
    await savePrefs();
  });

  // Unit selection
  el.unitButtons.addEventListener("click", async (ev) => {
    const btn = ev.target.closest(".unit-opt");
    if (!btn || state.isRunning) return;
    state.unitPjk = btn.dataset.unit;
    await savePrefs();
    renderUnitSection();
    renderPersonalSlots();
  });

  // Certificate upload (click & drag-drop)
  el.certDropzone.addEventListener("click", (ev) => {
    if (ev.target.closest("#btnRemoveCert")) return;
    el.certFileInput.click();
  });
  el.certFileInput.addEventListener("change", async () => {
    const f = el.certFileInput.files?.[0];
    el.certFileInput.value = "";
    if (f) await handleSingleSlotUpload(getActiveModeSpec().certSlotKey, f);
  });
  el.certDropzone.addEventListener("dragover", (ev) => {
    ev.preventDefault();
    el.certDropzone.classList.add("drag-over");
  });
  el.certDropzone.addEventListener("dragleave", () => el.certDropzone.classList.remove("drag-over"));
  el.certDropzone.addEventListener("drop", async (ev) => {
    ev.preventDefault();
    el.certDropzone.classList.remove("drag-over");
    const f = ev.dataTransfer?.files?.[0];
    if (f) await handleSingleSlotUpload(getActiveModeSpec().certSlotKey, f);
  });
  el.btnRemoveCert.addEventListener("click", async (ev) => {
    ev.stopPropagation();
    const key = getActiveModeSpec().certSlotKey;
    await deleteFileRecord(key);
    delete state.files[key];
    renderCertSection();
  });

  for (const r of document.querySelectorAll('input[name="certFallback"]')) {
    r.addEventListener("change", async () => {
      state.certFallback = r.value;
      await savePrefs();
    });
  }

  // Bulk file picker & drag-and-drop across entire Dokumentasi Pribadi section
  el.bulkDropzone.addEventListener("click", () => el.bulkFileInput.click());
  el.bulkFileInput.addEventListener("change", async () => {
    if (el.bulkFileInput.files?.length) {
      await handleBulkUpload(el.bulkFileInput.files);
      el.bulkFileInput.value = "";
    }
  });
  el.personalSection.addEventListener("dragover", (ev) => {
    ev.preventDefault();
    el.personalSection.classList.add("drag-over");
  });
  el.personalSection.addEventListener("dragleave", (ev) => {
    if (!el.personalSection.contains(ev.relatedTarget)) {
      el.personalSection.classList.remove("drag-over");
    }
  });
  el.personalSection.addEventListener("drop", async (ev) => {
    ev.preventDefault();
    el.personalSection.classList.remove("drag-over");
    if (ev.dataTransfer?.files?.length) {
      await handleBulkUpload(ev.dataTransfer.files);
    }
  });

  for (const r of document.querySelectorAll('input[name="missingPhotoAction"]')) {
    r.addEventListener("change", async () => {
      state.missingPhotoAction = r.value;
      await savePrefs();
    });
  }

  el.chkSlowMode.addEventListener("change", async () => {
    state.slowMode = el.chkSlowMode.checked;
    await savePrefs();
  });

  el.btnClearFiles.addEventListener("click", async () => {
    if (!confirm("Hapus semua foto pribadi & sertifikat yang tersimpan di ekstensi ini?")) return;
    await clearAllFileRecords();
    state.files = {};
    el.bulkFeedback.classList.add("hidden");
    renderCertSection();
    renderPersonalSlots();
  });

  // Main action buttons
  el.btnDryRun.addEventListener("click", () => runAutomation("dry_run"));
  el.btnRunLive.addEventListener("click", () => runAutomation("live"));
  el.btnStop.addEventListener("click", () => {
    state.stopRequested = true;
    if (state.pendingPauseResolve) {
      state.pendingPauseResolve("stop");
    }
    appendLog("Meminta penghentian proses...", "warn");
  });

  // Auto-refresh portal status when user switches or logs into Student Portal
  chrome.tabs.onActivated.addListener(() => {
    if (!state.isRunning) refreshPortalStatus();
  });
  chrome.tabs.onUpdated.addListener((tabId, changeInfo) => {
    if (!state.isRunning && changeInfo.status === "complete") {
      refreshPortalStatus();
    }
  });
}

// ─── Init ─────────────────────────────────────────────────────────────────────

(async function init() {
  await loadPrefsAndFiles();
  renderAll();
  bindEvents();
  await refreshPortalStatus();
})();
