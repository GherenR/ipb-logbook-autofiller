import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

import { ACTIVITY_CONFIG, LOGBOOK_ENTRIES } from "../data/mentor_7habits.js";
import { MPKMB_PJK_ACTIVITY_CONFIG, MPKMB_PJK_LOGBOOK_ENTRIES } from "../data/mpkmb_pjk.js";
import {
  computeTotalHours,
  detectIsLuringValue,
  extractActivityCellJabatan,
  extractExistingLogbookKeys,
  hasConflictingJabatan,
  matchActivityRowIndex,
  matchDroppedFileToSlot,
} from "../lib/logic.js";

const EXT_DIR = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");

test("manifest.json v2.0.0 is valid MV3 and exposes jpg + pdf assets", () => {
  const manifest = JSON.parse(fs.readFileSync(path.join(EXT_DIR, "manifest.json"), "utf8"));
  assert.equal(manifest.manifest_version, 3);
  assert.equal(manifest.version, "2.0.0");
  const resources = manifest.web_accessible_resources?.[0]?.resources || [];
  assert.ok(resources.includes("assets/bersama/*.jpg"));
  assert.ok(resources.includes("assets/mpkmb_pjk/*.pdf"));
});

test("7 Habits dataset has 9 entries / 45 hours and all bundled JPG assets exist", () => {
  assert.equal(LOGBOOK_ENTRIES.length, 9);
  assert.equal(computeTotalHours(LOGBOOK_ENTRIES), 45);
  for (const entry of LOGBOOK_ENTRIES) {
    if (entry.bundledAsset) {
      assert.ok(fs.existsSync(path.join(EXT_DIR, entry.bundledAsset)), `Missing ${entry.bundledAsset}`);
    }
  }
  for (const asset of Object.values(ACTIVITY_CONFIG.unit_photo_map)) {
    if (asset) {
      assert.ok(fs.existsSync(path.join(EXT_DIR, asset)), `Missing unit asset ${asset}`);
    }
  }
});

test("MPKMB PJK dataset has 31 entries / 180 hours and all 31 valid PDFs exist", () => {
  assert.equal(MPKMB_PJK_LOGBOOK_ENTRIES.length, 31);
  assert.equal(computeTotalHours(MPKMB_PJK_LOGBOOK_ENTRIES), 180);
  assert.equal(MPKMB_PJK_LOGBOOK_ENTRIES[0].tanggal, "24/03/2026");
  assert.equal(MPKMB_PJK_LOGBOOK_ENTRIES[30].tanggal, "23/08/2026");
  assert.ok(fs.existsSync(path.join(EXT_DIR, MPKMB_PJK_ACTIVITY_CONFIG.dokumen_pendukung_fallback_asset)));

  const seen = new Set();
  for (const entry of MPKMB_PJK_LOGBOOK_ENTRIES) {
    assert.ok(!entry.tempatPelaksanaan.includes("Auditotium"), `Typo in row ${entry.rowNo}`);
    assert.equal(entry.sumberDokumentasi, "bersama");
    const full = path.join(EXT_DIR, entry.bundledAsset);
    assert.ok(fs.existsSync(full), `Missing PDF ${entry.bundledAsset}`);
    const head = fs.readFileSync(full).subarray(0, 4).toString("ascii");
    assert.equal(head, "%PDF", `Invalid PDF header for ${entry.bundledAsset}`);
    seen.add(entry.defaultFilename);
  }
  assert.equal(seen.size, 31);
});

test("jabatan-aware activity matching distinguishes Peserta vs Anggota in same semester", () => {
  assert.equal(extractActivityCellJabatan("MPKMB IPB 63, Anggota"), "anggota");
  assert.equal(extractActivityCellJabatan("MPKMB IPB 63, Peserta"), "peserta");
  assert.equal(extractActivityCellJabatan("MPKMB IPB 63, Sekretaris"), "sekretaris");
  assert.equal(hasConflictingJabatan(["MPKMB IPB 63, Peserta", "2025/2026 Semester Genap"], "Anggota"), true);
  assert.equal(hasConflictingJabatan(["MPKMB IPB 63, Anggota", "2025/2026 Semester Genap"], "Anggota"), false);
  assert.equal(hasConflictingJabatan(["MPKMB IPB 63", "2025/2026 Semester Genap"], "Anggota"), false);

  const tableRows = [
    ["1", "Masa Pengenalan Kampus Mahasiswa Baru (MPKMB) IPB 63 X Agrisymphony (AGSN) 2026, Peserta", "2025/2026 Semester Genap"],
    ["2", "Masa Pengenalan Kampus Mahasiswa Baru (MPKMB) IPB 63 X Agrisymphony (AGSN) 2026, Anggota", "2025/2026 Semester Genap"],
  ];
  const names = [MPKMB_PJK_ACTIVITY_CONFIG.nama_kegiatan, ...MPKMB_PJK_ACTIVITY_CONFIG.nama_kegiatan_alternatif];
  assert.equal(matchActivityRowIndex(tableRows, names, "2025/2026 Semester Genap", "Anggota"), 1);
  assert.equal(matchActivityRowIndex(tableRows, names, "2025/2026 Semester Genap", "Peserta"), 0);
  assert.equal(matchActivityRowIndex(tableRows, names, "2025/2026 Semester Genap", "Ketua"), null);
});

test("existing logic helpers work for both modes", () => {
  assert.equal(detectIsLuringValue("Online, Discord", "Hybrid", "Daring"), "false");
  assert.equal(detectIsLuringValue("Offline, Auditorium Andi Hakim Nasution", "Hybrid", "Luring"), "true");

  const keys = extractExistingLogbookKeys(["24 Maret 2026, 13:00 - 14:00"]);
  assert.ok(keys.has("24/03/2026"));
  assert.ok(keys.has("24/03/2026_13:00"));

  assert.equal(matchDroppedFileToSlot("SK_Panitia_MPKMB.pdf", LOGBOOK_ENTRIES, "1"), "cert");
  assert.equal(matchDroppedFileToSlot("dokumentasi_day1_batch1.jpg", LOGBOOK_ENTRIES, "1"), "row3_d1b1");
});
