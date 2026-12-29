/**
 * lib/image_utils.js
 * Auto-kompres foto berukuran besar (agar cepat & tidak ditolak batas ukuran Student Portal IPB)
 * serta konversi Blob/Asset ekstensi -> payload base64 untuk injeksi DataTransfer.
 */

const MAX_DIMENSION = 1600;
const COMPRESS_THRESHOLD_BYTES = 900 * 1024; // 900 KB
const JPEG_QUALITY = 0.84;

function arrayBufferToBase64(buffer) {
  const bytes = new Uint8Array(buffer);
  const chunkSize = 0x8000;
  let binary = "";
  for (let i = 0; i < bytes.length; i += chunkSize) {
    binary += String.fromCharCode.apply(null, bytes.subarray(i, i + chunkSize));
  }
  return btoa(binary);
}

function loadImageFromBlob(blob) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = (err) => {
      URL.revokeObjectURL(url);
      reject(err);
    };
    img.src = url;
  });
}

function canvasToBlob(canvas, mimeType, quality) {
  return new Promise((resolve, reject) => {
    canvas.toBlob(
      (blob) => {
        if (blob) resolve(blob);
        else reject(new Error("Gagal mengonversi gambar"));
      },
      mimeType,
      quality
    );
  });
}

/**
 * Proses file unggahan user (JPG/PNG/WebP/PDF):
 * - Foto > 900 KB atau resolusi > 1600px otomatis diperkecil & dikompres menjadi JPEG ringan
 * - PDF disimpan apa adanya
 */
export async function processUserFile(file) {
  const isPdf = file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf");
  const isImage = file.type.startsWith("image/") || /\.(jpe?g|png|webp)$/i.test(file.name);

  if (!isPdf && !isImage) {
    throw new Error("Format file harus JPG, PNG, WebP, atau PDF.");
  }

  let finalBlob = file;
  let finalName = file.name;
  let finalType = file.type || (isPdf ? "application/pdf" : "image/jpeg");
  let compressed = false;

  if (isImage) {
    try {
      const img = await loadImageFromBlob(file);
      const needsResize = img.width > MAX_DIMENSION || img.height > MAX_DIMENSION;
      const needsCompress = file.size > COMPRESS_THRESHOLD_BYTES;

      if (needsResize || needsCompress) {
        const scale = Math.min(1, MAX_DIMENSION / Math.max(img.width, img.height));
        const targetW = Math.max(1, Math.round(img.width * scale));
        const targetH = Math.max(1, Math.round(img.height * scale));

        const canvas = document.createElement("canvas");
        canvas.width = targetW;
        canvas.height = targetH;
        const ctx = canvas.getContext("2d");
        // Isi latar putih agar PNG transparan rapi saat jadi JPEG
        ctx.fillStyle = "#ffffff";
        ctx.fillRect(0, 0, targetW, targetH);
        ctx.drawImage(img, 0, 0, targetW, targetH);

        const candidate = await canvasToBlob(canvas, "image/jpeg", JPEG_QUALITY);
        if (candidate.size < file.size || needsResize) {
          finalBlob = candidate;
          finalType = "image/jpeg";
          finalName = file.name.replace(/\.[^.]+$/, "") + ".jpg";
          compressed = true;
        }
      }
    } catch (err) {
      console.warn("[image_utils] Skip kompresi, pakai file asli:", err);
    }
  }

  const buffer = await finalBlob.arrayBuffer();
  const base64 = arrayBufferToBase64(buffer);

  return {
    name: finalName,
    type: finalType,
    size: finalBlob.size,
    originalSize: file.size,
    compressed,
    base64,
  };
}

/**
 * Ambil foto bersama yang dibundle di dalam ekstensi sebagai payload siap injeksi.
 */
export async function fetchBundledAssetPayload(assetRelativePath, filename) {
  const url = chrome.runtime.getURL(assetRelativePath);
  const resp = await fetch(url);
  if (!resp.ok) {
    throw new Error(`Gagal memuat aset bersama: ${assetRelativePath}`);
  }
  const blob = await resp.blob();
  const buffer = await blob.arrayBuffer();
  const isPdf = String(filename || assetRelativePath).toLowerCase().endsWith(".pdf");
  return {
    name: filename || assetRelativePath.split("/").pop() || (isPdf ? "dokumen.pdf" : "dokumentasi.jpg"),
    type: blob.type || (isPdf ? "application/pdf" : "image/jpeg"),
    size: blob.size,
    base64: arrayBufferToBase64(buffer),
  };
}
