/**
 * lib/logic.js
 * Pure ES module logic (zero Chrome/DOM dependency -> 100% unit-testable in Node.js).
 */

const INDO_MONTHS = {
  januari: "01",
  jan: "01",
  februari: "02",
  feb: "02",
  maret: "03",
  mar: "03",
  april: "04",
  apr: "04",
  mei: "05",
  juni: "06",
  jun: "06",
  juli: "07",
  jul: "07",
  agustus: "08",
  agu: "08",
  ags: "08",
  september: "09",
  sep: "09",
  oktober: "10",
  okt: "10",
  november: "11",
  nov: "11",
  desember: "12",
  des: "12",
};

export function formatTime(raw) {
  const s = String(raw || "").trim();
  if (!s) return "";
  const parts = s.replace(/\./g, ":").split(":");
  if (parts.length >= 2) {
    const h = Number.parseInt(parts[0], 10);
    const m = Number.parseInt(parts[1], 10);
    if (!Number.isNaN(h) && !Number.isNaN(m)) {
      return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
    }
  }
  return s;
}

export function computeTotalHours(entries) {
  let totalMinutes = 0;
  for (const e of entries || []) {
    const sParts = formatTime(e.jamMulai).split(":");
    const eParts = formatTime(e.jamSelesai).split(":");
    if (sParts.length < 2 || eParts.length < 2) continue;
    const sMin = Number.parseInt(sParts[0], 10) * 60 + Number.parseInt(sParts[1], 10);
    const eMin = Number.parseInt(eParts[0], 10) * 60 + Number.parseInt(eParts[1], 10);
    if (!Number.isNaN(sMin) && !Number.isNaN(eMin) && eMin > sMin) {
      totalMinutes += eMin - sMin;
    }
  }
  return Math.round((totalMinutes / 60) * 100) / 100;
}

export function detectIsLuringValue(tempatPelaksanaan, defaultTipe = "Hybrid", tipeBaris = "") {
  const tb = String(tipeBaris || "").trim().toLowerCase();
  if (tb) {
    if (tb.includes("daring") || tb.includes("online")) return "false";
    if (tb.includes("luring") || tb.includes("offline")) return "true";
    if (tb.includes("hybrid")) return "";
  }

  const src = String(tempatPelaksanaan || "").trim().toLowerCase();
  if (/\b(online|daring|zoom|ipb class|website)\b/.test(src)) return "false";
  if (/\b(offline|luring)\b/.test(src)) return "true";
  if (/\bhybrid\b/.test(src)) return "";

  const fb = String(defaultTipe || "Hybrid").trim().toLowerCase();
  if (fb === "online" || fb === "daring") return "false";
  if (fb === "offline" || fb === "luring") return "true";
  return "";
}

export function parseIndoDate(dateStr) {
  if (!dateStr) return "";
  const text = String(dateStr).split(",")[0].trim();
  const match = text.match(/\b(\d{1,2})\s+([A-Za-z]+)\s+(20\d{2})\b/);
  if (!match) {
    const slash = text.match(/\b(\d{1,2})\/(\d{1,2})\/(20\d{2})\b/);
    if (slash) {
      return `${String(Number.parseInt(slash[1], 10)).padStart(2, "0")}/${String(
        Number.parseInt(slash[2], 10)
      ).padStart(2, "0")}/${slash[3]}`;
    }
    return "";
  }
  const day = Number.parseInt(match[1], 10);
  const mNum = INDO_MONTHS[match[2].toLowerCase()];
  if (!mNum) return "";
  return `${String(day).padStart(2, "0")}/${mNum}/${match[3]}`;
}

export function extractExistingLogbookKeys(rawCellTexts) {
  const existing = new Set();
  for (const text of rawCellTexts || []) {
    const parsedDate = parseIndoDate(text);
    if (!parsedDate) continue;
    existing.add(parsedDate);
    const timeMatch = String(text).match(/(\d{1,2})[:.](\d{2})/);
    if (timeMatch) {
      const h = String(Number.parseInt(timeMatch[1], 10)).padStart(2, "0");
      const m = String(Number.parseInt(timeMatch[2], 10)).padStart(2, "0");
      existing.add(`${parsedDate}_${h}:${m}`);
    }
  }
  return existing;
}

export function isAktivitasIndexUrl(url) {
  const current = String(url || "").trim().toLowerCase().split("?")[0].replace(/\/+$/, "");
  if (!current.includes("aktivitaskampusmerdeka")) return false;
  if (["tambah", "detail", "ubah", "edit", "delete"].some((seg) => current.includes(seg))) {
    return false;
  }
  return (
    current.endsWith("/aktivitaskampusmerdeka") || current.endsWith("/aktivitaskampusmerdeka/index")
  );
}

export function cleanActivityCellTitle(cellText) {
  const cleaned = String(cellText || "")
    .trim()
    .replace(/,\s*(peserta|anggota|ketua|wakil ketua|pengurus|panitia|mentor|fasilitator|sekretaris|bendahara)\s*$/i, "");
  return cleaned.replace(/\s+/g, " ").trim().toLowerCase();
}

export function extractActivityCellJabatan(cellText) {
  const m = String(cellText || "")
    .trim()
    .match(/,\s*(peserta|anggota|ketua|wakil ketua|pengurus|panitia|mentor|fasilitator|sekretaris|bendahara)\s*$/i);
  return m ? m[1].trim().toLowerCase() : "";
}

export function hasConflictingJabatan(cellTexts, expectedJabatan = "") {
  const target = String(expectedJabatan || "").trim().toLowerCase();
  if (!target) return false;
  const found = new Set();
  for (const t of cellTexts || []) {
    const jab = extractActivityCellJabatan(t);
    if (jab) found.add(jab);
  }
  return found.size > 0 && !found.has(target);
}

export function extractSemesterPolarity(text) {
  const low = String(text || "").toLowerCase();
  if (/\bgenap\b/.test(low)) return "genap";
  if (/\bganjil\b/.test(low)) return "ganjil";
  return null;
}

export function extractAcademicYear(text) {
  const m = String(text || "").match(/\b(20\d{2})\s*\/\s*(20\d{2})\b/);
  return m ? `${m[1]}/${m[2]}` : null;
}

export function hasConflictingSemester(rowText, expectedSemester) {
  if (!expectedSemester) return false;
  const expPol = extractSemesterPolarity(expectedSemester);
  const rowPol = extractSemesterPolarity(rowText);
  if (expPol && rowPol && expPol !== rowPol) return true;

  const expAy = extractAcademicYear(expectedSemester);
  const rowAy = extractAcademicYear(rowText);
  if (expAy && rowAy && expAy !== rowAy) return true;

  return false;
}

export function hasConflictingYear(titleText, targetYear) {
  if (!targetYear) return false;
  const stripped = String(titleText || "").replace(/\b20\d{2}\s*\/\s*20\d{2}\b/g, " ");
  const matches = stripped.match(/\b(20\d{2})\b/g) || [];
  const yearsFound = new Set(matches);
  return yearsFound.size > 0 && !yearsFound.has(targetYear);
}

export function matchActivityRowIndex(rowsCells, names, expectedSemester = "", expectedJabatan = "") {
  if (!Array.isArray(rowsCells) || rowsCells.length === 0) return null;

  let targetYear = null;
  for (const name of names || []) {
    const m = String(name).match(/\b(20\d{2})\b/);
    if (m) {
      targetYear = m[1];
      break;
    }
  }

  const rowRecords = [];
  for (let idx = 0; idx < rowsCells.length; idx++) {
    const cellTexts = rowsCells[idx];
    if (!cellTexts || cellTexts.length === 0) continue;
    const rowFullLower = cellTexts.join(" ").toLowerCase();
    if (hasConflictingSemester(rowFullLower, expectedSemester)) continue;
    if (hasConflictingJabatan(cellTexts, expectedJabatan)) continue;
    const cleanedCells = cellTexts.map(cleanActivityCellTitle);
    if (hasConflictingYear(cleanedCells.join(" "), targetYear)) continue;
    const isRejected = rowFullLower.includes("ditolak");
    rowRecords.push({ isRejected, idx, rowFullLower, cleanedCells });
  }

  rowRecords.sort((a, b) => Number(a.isRejected) - Number(b.isRejected));

  // Tahap 1: Exact match judul
  for (const name of names || []) {
    const nameClean = String(name).replace(/\s+/g, " ").trim().toLowerCase();
    for (const rec of rowRecords) {
      if (rec.cleanedCells.some((c) => c === nameClean)) return rec.idx;
    }
  }

  // Tahap 2: Partial match judul (semester sudah dijamin cocok)
  const expPol = extractSemesterPolarity(expectedSemester);
  for (const name of names || []) {
    const nameClean = String(name).replace(/\s+/g, " ").trim().toLowerCase();
    const nameNoYear = nameClean.replace(/\b20\d{2}\b/g, "").replace(/\s+/g, " ").trim();
    const candidates = nameNoYear.length >= 6 ? [nameClean, nameNoYear] : [nameClean];
    for (const cand of candidates) {
      for (const rec of rowRecords) {
        if (cand === nameNoYear && expPol) {
          const rowPol = extractSemesterPolarity(rec.rowFullLower);
          if (rowPol !== expPol) continue;
        }
        if (rec.cleanedCells.some((c) => c.includes(cand))) return rec.idx;
      }
    }
  }

  return null;
}

export function isCertificateFilename(filename) {
  const stem = String(filename || "")
    .replace(/\.[^.]+$/, "")
    .trim()
    .toLowerCase();
  if (["sertifikat", "surat_tugas", "surat tugas", "surattugas"].some((k) => stem.includes(k))) {
    return true;
  }
  return /(^|[_\-\s])sk($|[_\-\s\d])/.test(stem);
}

export function extractDayBatch(text) {
  const norm = String(text || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .trim();
  if (!norm) return { day: null, batch: null };

  const mDb = norm.match(/\bd([123])\s*b([12])\b/);
  if (mDb) return { day: mDb[1], batch: mDb[2] };

  const mBd = norm.match(/\bb([12])\s*d([123])\b/);
  if (mBd) return { day: mBd[2], batch: mBd[1] };

  let day = null;
  let batch = null;

  const mDay = norm.match(/\b(?:day|hari)\s*([123])\b/) || norm.match(/\bd([123])\b/);
  if (mDay) day = mDay[1];

  const mBatch = norm.match(/\b(?:batch|tahap)\s*([12])\b/) || norm.match(/\bb([12])\b/);
  if (mBatch) batch = mBatch[1];

  return { day, batch };
}

export function getPersonalSlots(entries, unitPjk = "1") {
  const unitKey = String(unitPjk || "1").trim();
  return (entries || []).filter((e) => {
    if (e.sumberDokumentasi === "pribadi") return true;
    if (e.sumberDokumentasi === "unit" && unitKey === "5") return true;
    return false;
  });
}

/**
 * Cocokkan file dari bulk drag-and-drop ke slot sertifikat atau slot sesi logbook pribadi.
 * Mengembalikan 'cert', entry.id, atau null jika nama file generik (mis. IMG_1234.jpg).
 */
export function matchDroppedFileToSlot(filename, entries, unitPjk = "1") {
  const fname = String(filename || "").trim();
  if (!fname) return null;

  if (isCertificateFilename(fname)) return "cert";

  const stem = fname.replace(/\.[^.]+$/, "");
  const stemLow = stem.toLowerCase();
  const stemNorm = stemLow.replace(/[^a-z0-9]+/g, " ").trim();

  // Pencerdasan #2 (khusus Unit 5 atau override manual)
  const p2Entry = (entries || []).find((e) => e.sumberDokumentasi === "unit");
  if (p2Entry && String(unitPjk) === "5") {
    if (
      ["07-04", "07_04", "04-07", "04_07", "vokasi"].some((k) => stemLow.includes(k)) ||
      (stemNorm.includes("pencerdasan") && /\b2\b/.test(stemNorm) && !/\bpencerdasan\s*1\b/.test(stemNorm))
    ) {
      return p2Entry.id;
    }
  }

  // Batch + Day exact pairing untuk 6 sesi Day 1-3 Batch 1-2
  const { day, batch } = extractDayBatch(stem);
  if (day && batch) {
    for (const entry of entries || []) {
      if (entry.sumberDokumentasi !== "pribadi") continue;
      const target = extractDayBatch(`${entry.defaultFilename} ${entry.labelSingkat} ${entry.deskripsi}`);
      if (target.day === day && target.batch === batch) {
        return entry.id;
      }
    }
  }

  return null;
}

export function formatFileSize(bytes) {
  const n = Number(bytes) || 0;
  if (n < 1024) return `${n} B`;
  if (n < 1024 * 1024) return `${(n / 1024).toFixed(1)} KB`;
  return `${(n / (1024 * 1024)).toFixed(2)} MB`;
}
