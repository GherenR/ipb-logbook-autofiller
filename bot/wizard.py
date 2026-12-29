"""
bot/wizard.py
─────────────
Interactive CLI Wizard & Quick Menu ramah pemula:
  - Pengguna pertama kali: dipandu setup 1 menit (Username Student Portal IPB, password,
    aktivitas, pembimbing, mode).
  - Pengguna yang sudah pernah menjalankan: langsung tampil Menu Cepat 1 tombol
    (Enter untuk jalan cepat, atau ubah akun / dry-run / tambah akun multi-user).
"""

import getpass
import json
from pathlib import Path
from typing import Any, Optional

from colorama import Fore, Style  # type: ignore

PLACEHOLDER_USERNAMES = {
    "",
    "your_nim_or_username",
    "nim_user1",
    "masukkan_username_atau_nim_ipb",
    "masukkan_username_portal_ipb",
}


def normalize_ipb_username(raw: str) -> str:
    """
    Bersihkan input username Student Portal IPB.
    Jika pengguna telanjur mengetik email lengkap ('budi123@apps.ipb.ac.id'),
    otomatis ambil bagian sebelum '@' agar tetap berhasil login.
    """
    cleaned = (raw or "").strip()
    if "@" in cleaned and cleaned.lower().endswith(("ipb.ac.id", "apps.ipb.ac.id")):
        cleaned = cleaned.split("@", 1)[0].strip()
    return cleaned


def needs_wizard(users: list[dict[str, Any]]) -> bool:
    """True jika config/users.json belum ada, kosong, atau masih berisi placeholder."""
    if not users:
        return True
    first = users[0]
    uname = str(first.get("username", "")).strip().lower()
    pwd = str(first.get("password", "")).strip().lower()
    return uname in PLACEHOLDER_USERNAMES or not pwd or "masukkan_password" in pwd


def _prompt(label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    try:
        val = input(f"{Fore.CYAN}{label}{suffix}: {Style.RESET_ALL}").strip()
    except EOFError:
        return default
    return val if val else default


def _prompt_password(label: str) -> str:
    print(f"   {Fore.YELLOW}(Saat diketik, layar memang terlihat kosong/tanpa bintang demi keamanan — ketik saja lalu ENTER){Style.RESET_ALL}")
    while True:
        try:
            pwd = getpass.getpass(f"{Fore.CYAN}{label}: {Style.RESET_ALL}")
        except (EOFError, Exception):
            pwd = input(f"{Fore.CYAN}{label}: {Style.RESET_ALL}")
        if pwd.strip():
            return pwd
        print(f"{Fore.YELLOW}   Password tidak boleh kosong, coba lagi.{Style.RESET_ALL}")


def run_quick_menu(
    users: list[dict[str, Any]],
    activities: dict[str, Any],
    settings: dict[str, Any],
    users_path: Path,
) -> tuple[list[dict[str, Any]], Optional[str], Optional[str]]:
    """
    Menu cepat saat pengguna yang sudah pernah menjalankan klik 2x run.bat lagi.
    Tekan ENTER langsung = jalan dengan akun tersimpan; atau pilih opsi 2/3/4.
    Returns: (users_list, run_mode_override_or_None, sheet_url_override_or_None)
    """
    summary = ", ".join(
        f"{u.get('display_name', u.get('username'))} ({'+'.join(u.get('activities', ['OMB', '7Habits']))})"
        for u in users
    )
    print(f"\n{Fore.CYAN}{'=' * 64}")
    print("   IPB LOGBOOK AUTO-FILLER v4.0 — MENU CEPAT")
    print(f"{'=' * 64}{Style.RESET_ALL}")
    print(f"  Akun tersimpan: {Fore.GREEN}{summary}{Style.RESET_ALL}\n")
    print("   [1] Jalankan langsung dengan akun tersimpan (LIVE)  [Enter = Default]")
    print("   [2] Simulasi dulu tanpa simpan (DRY RUN)")
    print("   [3] Ganti akun / ubah password / ubah pilihan aktivitas (Wizard)")
    print("   [4] Tambah akun baru untuk Multi-User (jalankan barengan)")
    print()

    choice = _prompt("Pilih menu (1/2/3/4)", default="1")
    if choice == "2":
        return users, "dry_run", None
    if choice == "3":
        new_users, mode, sheet_url = run_interactive_wizard(activities, settings, users_path, existing_users=None)
        return new_users, mode, sheet_url
    if choice == "4":
        all_users, mode, sheet_url = run_interactive_wizard(activities, settings, users_path, existing_users=users)
        return all_users, mode, sheet_url
    return users, "live", None


def run_interactive_wizard(
    activities: dict[str, Any],
    settings: dict[str, Any],
    users_path: Path,
    existing_users: Optional[list[dict[str, Any]]] = None,
) -> tuple[list[dict[str, Any]], str, str]:
    """
    Pandu pengguna mengisi kredensial & pilihan secara interaktif.
    Jika `existing_users` diberikan, akun baru akan ditambahkan (mode Multi-User).
    Returns: (users_list, run_mode, sheet_url)
    """
    is_append = bool(existing_users)
    title = "TAMBAH AKUN MULTI-USER" if is_append else "SETUP CEPAT — IPB LOGBOOK AUTO-FILLER v4.0"

    print(f"\n{Fore.CYAN}{'=' * 64}")
    print(f"   {title}")
    print(f"{'=' * 64}{Style.RESET_ALL}")
    print("  Tekan ENTER langsung pada pertanyaan ber-default [seperti ini]")
    print("  jika ingin memakai pengaturan bawaan.\n")

    # 1. Username & Password Student Portal IPB
    print(f"   {Fore.YELLOW}(Pakai username akun IPB sebelum @apps.ipb.ac.id, BUKAN NIM.")
    print(f"    Contoh: kalau email IPB kamu budi123@apps.ipb.ac.id, ketik: budi123){Style.RESET_ALL}")
    username = ""
    while not username:
        raw_user = _prompt("1. Username Student Portal IPB")
        username = normalize_ipb_username(raw_user)
        if raw_user and username != raw_user.strip():
            print(f"   {Fore.GREEN}[i] Domain email otomatis dibersihkan -> memakai username: {username}{Style.RESET_ALL}")
        if not username:
            print(f"{Fore.YELLOW}   Username tidak boleh kosong.{Style.RESET_ALL}")

    print()
    password = _prompt_password("2. Password Student Portal IPB")
    display_name = _prompt("3. Nama panggilan (untuk tampilan log)", default=username)

    # 2. Pilih Aktivitas
    print(f"\n{Fore.CYAN}4. Pilih paket / aktivitas yang ingin diisi:{Style.RESET_ALL}")
    print("   [1] Peserta: OMB + 7 Habits (Keduanya)  [Default]")
    print("   [2] Peserta: OMB (MPKMB 62) saja")
    print("   [3] Peserta: 7 Habits saja")
    if "MPKMB_PJK" in activities:
        print("   [4] PJK: Convert MPKMB 63 x AGSN 2026 (Mode PJK — 31 logbook + PDF Notulen)")
        print("   [5] Kustom (pilih kombinasi aktivitas sendiri)")
        act_choice = _prompt("   Pilihan (1/2/3/4/5)", default="1")
    else:
        act_choice = _prompt("   Pilihan (1/2/3)", default="1")

    if act_choice == "2":
        chosen_activities = ["OMB"]
    elif act_choice == "3":
        chosen_activities = ["7Habits"]
    elif act_choice == "4" and "MPKMB_PJK" in activities:
        chosen_activities = ["MPKMB_PJK"]
    elif act_choice == "5" and "MPKMB_PJK" in activities:
        all_keys = list(activities.keys())
        print(f"   {Fore.YELLOW}(Masukkan nomor dipisah koma, contoh: 1,3){Style.RESET_ALL}")
        for idx, key in enumerate(all_keys, start=1):
            label = activities[key].get("nama_kegiatan", key)
            print(f"     [{idx}] {key} — {label}")
        raw_combo = _prompt("   Kombinasi", default="1,2")
        picked: list[str] = []
        for token in raw_combo.replace(" ", "").split(","):
            if token.isdigit():
                pos = int(token) - 1
                if 0 <= pos < len(all_keys) and all_keys[pos] not in picked:
                    picked.append(all_keys[pos])
        chosen_activities = picked or [k for k in ("OMB", "7Habits") if k in activities] or all_keys
    else:
        chosen_activities = [k for k in ("OMB", "7Habits") if k in activities] or list(activities.keys())

    # 3. Pembimbing IPB (OMB/MPKMB selalu otomatis Pak Muh. Faturokhman; 7 Habits & MPKMB_PJK bisa pilih)
    default_pembimbing = (
        activities.get("OMB", {}).get("pembimbing_ipb")
        or activities.get("7Habits", {}).get("pembimbing_ipb")
        or "Faturokhman"
    )
    pembimbing_by_activity: dict[str, str] = {"OMB": default_pembimbing}
    jabatan_by_activity: dict[str, str] = {}

    step_no = 5
    if "7Habits" in chosen_activities:
        print(f"\n{Fore.CYAN}{step_no}. Dosen Pembimbing IPB untuk 7 Habits (jika aktivitas belum dibuat):{Style.RESET_ALL}")
        if "OMB" in chosen_activities:
            print(f"   {Fore.YELLOW}(Catatan: Untuk OMB/MPKMB selalu otomatis Pak Muh. Faturokhman){Style.RESET_ALL}")
        print("   [1] Pak Muh. Faturokhman  [Tekan ENTER langsung = Default]")
        print("   [2] Dosen / PJK lain (ketik nama dosennya sendiri)")
        dosen_choice = _prompt("   Pilihan (1/2)", default="1")
        if dosen_choice == "1":
            pembimbing_7h = default_pembimbing
        elif dosen_choice == "2":
            print(
                f"   {Fore.YELLOW}(Ketik minimal 3 huruf nama dosen tanpa gelar, "
                f"contoh: Budi Santoso atau nama belakangnya saja){Style.RESET_ALL}"
            )
            custom_dosen = ""
            while len(custom_dosen) < 3:
                custom_dosen = _prompt("   Nama Dosen Pembimbing 7 Habits")
                if len(custom_dosen) < 3:
                    print(f"   {Fore.YELLOW}Masukkan minimal 3 huruf agar portal bisa mencari namanya.{Style.RESET_ALL}")
            pembimbing_7h = custom_dosen
        elif len(dosen_choice) >= 3:
            # Jika user langsung mengetik nama dosen di prompt 1/2, terima langsung
            pembimbing_7h = dosen_choice
            print(f"   {Fore.GREEN}[i] Memakai Dosen Pembimbing 7 Habits: {pembimbing_7h}{Style.RESET_ALL}")
        else:
            pembimbing_7h = default_pembimbing

        pembimbing_by_activity["7Habits"] = pembimbing_7h
        step_no += 1
    elif "OMB" in chosen_activities:
        print(f"\n   {Fore.GREEN}[i] Pembimbing OMB/MPKMB otomatis diatur ke: Pak Muh. Faturokhman{Style.RESET_ALL}")

    if "MPKMB_PJK" in chosen_activities:
        pjk_cfg = activities["MPKMB_PJK"]
        default_pjk_dosen = str(pjk_cfg.get("pembimbing_ipb") or default_pembimbing)
        default_pjk_jabatan = str(pjk_cfg.get("jabatan_text") or "Anggota")

        print(f"\n{Fore.CYAN}{step_no}. Dosen Pembimbing IPB untuk MPKMB PJK (jika aktivitas belum dibuat):{Style.RESET_ALL}")
        print(f"   [1] Pak Muh. {default_pjk_dosen}  [Tekan ENTER langsung = Default]")
        print("   [2] Dosen Pembimbing lain (ketik nama dosennya sendiri)")
        pjk_dosen_choice = _prompt("   Pilihan (1/2)", default="1")
        if pjk_dosen_choice == "1":
            pembimbing_pjk = default_pjk_dosen
        elif pjk_dosen_choice == "2":
            print(
                f"   {Fore.YELLOW}(Ketik minimal 3 huruf nama dosen tanpa gelar, "
                f"contoh: Budi Santoso atau nama belakangnya saja){Style.RESET_ALL}"
            )
            custom_dosen = ""
            while len(custom_dosen) < 3:
                custom_dosen = _prompt("   Nama Dosen Pembimbing MPKMB PJK")
                if len(custom_dosen) < 3:
                    print(f"   {Fore.YELLOW}Masukkan minimal 3 huruf agar portal bisa mencari namanya.{Style.RESET_ALL}")
            pembimbing_pjk = custom_dosen
        elif len(pjk_dosen_choice) >= 3:
            pembimbing_pjk = pjk_dosen_choice
            print(f"   {Fore.GREEN}[i] Memakai Dosen Pembimbing MPKMB PJK: {pembimbing_pjk}{Style.RESET_ALL}")
        else:
            pembimbing_pjk = default_pjk_dosen

        pembimbing_by_activity["MPKMB_PJK"] = pembimbing_pjk
        step_no += 1

        print(f"\n{Fore.CYAN}{step_no}. Jabatan / Peran di MPKMB PJK (harus sesuai di portal):{Style.RESET_ALL}")
        print(f"   [1] {default_pjk_jabatan}  [Tekan ENTER langsung = Default]")
        print("   [2] Jabatan lain (ketik sesuai di portal, misal: Ketua / Wakil Ketua / Pengurus / Panitia)")
        jab_choice = _prompt("   Pilihan (1/2)", default="1")
        if jab_choice == "1":
            chosen_jabatan = default_pjk_jabatan
        elif jab_choice == "2":
            custom_jab = ""
            while len(custom_jab) < 3:
                custom_jab = _prompt("   Jabatan di Student Portal")
                if len(custom_jab) < 3:
                    print(f"   {Fore.YELLOW}Masukkan minimal 3 huruf jabatan yang valid.{Style.RESET_ALL}")
            chosen_jabatan = custom_jab
        elif len(jab_choice) >= 3:
            chosen_jabatan = jab_choice
            print(f"   {Fore.GREEN}[i] Memakai Jabatan MPKMB PJK: {chosen_jabatan}{Style.RESET_ALL}")
        else:
            chosen_jabatan = default_pjk_jabatan

        jabatan_by_activity["MPKMB_PJK"] = chosen_jabatan
        step_no += 1

    # 4. Lampiran Sertifikat saat membuat aktivitas baru
    print(f"\n{Fore.CYAN}{step_no}. Lampiran Sertifikat (hanya dipakai jika aktivitas belum ada di portal):{Style.RESET_ALL}")
    print("   [1] Pilih file sertifikat sendiri di Chrome (bot isi semua form lain dulu,")
    print("       sorot kolom File, lalu pause sampai kamu pilih sertifikat & tekan ENTER) [Tekan ENTER = Default]")
    print("   [2] Otomatis pakai foto dokumentasi sementara (bisa diganti sertifikat lewat 'Ubah' sebelum Finalisasi)")
    cert_choice = _prompt("   Pilihan (1/2)", default="1")
    cert_mode = "auto" if cert_choice == "2" else "manual"
    step_no += 1

    # 5. Sumber data logbook
    print(f"\n{Fore.CYAN}{step_no}. Sumber data isi logbook:{Style.RESET_ALL}")
    print("   [1] Data bawaan siap pakai (OMB, 7 Habits, & MPKMB PJK lokal)  [Tekan ENTER = Default]")
    print("   [2] Link Google Sheet publik sendiri (Anyone with the link)")
    src_choice = _prompt("   Pilihan (1/2)", default="1")
    sheet_url = ""
    if src_choice == "2":
        sheet_url = _prompt("   Paste link Google Sheet publik kamu")
    step_no += 1

    # 6. Mode eksekusi
    print(f"\n{Fore.CYAN}{step_no}. Mode jalankan:{Style.RESET_ALL}")
    print("   [1] LIVE — Isi & langsung simpan ke Student Portal  [Tekan ENTER = Default]")
    print("   [2] DRY RUN — Simulasi saja (tidak klik simpan)")
    mode_choice = _prompt("   Pilihan (1/2)", default="1")
    run_mode = "dry_run" if mode_choice == "2" else "live"

    user_entry: dict[str, Any] = {
        "username": username,
        "password": password,
        "display_name": display_name,
        "activities": chosen_activities,
        "pembimbing_ipb_by_activity": pembimbing_by_activity,
        "cert_mode": cert_mode,
    }
    if jabatan_by_activity:
        user_entry["jabatan_by_activity"] = jabatan_by_activity

    if is_append and existing_users:
        merged = [u for u in existing_users if str(u.get("username", "")).lower() != username.lower()]
        merged.append(user_entry)
        final_users = merged
    else:
        final_users = [user_entry]

    # 6. Opsi simpan lokal
    save_ans = _prompt(
        "\nSimpan akun ini ke config/users.json lokal agar besok langsung jalan? (y/n)",
        default="y",
    ).lower()
    if save_ans in ("y", "ya", "yes"):
        users_path.parent.mkdir(parents=True, exist_ok=True)
        users_path.write_text(
            json.dumps(final_users, indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(
            f"{Fore.GREEN}  [OK] Tersimpan lokal di config/users.json ({len(final_users)} akun; "
            f"diabaikan Git & tidak dikirim ke mana pun).{Style.RESET_ALL}\n"
        )
    else:
        print(f"{Fore.GREEN}  [OK] Mode sekali jalan (password tidak disimpan ke file).{Style.RESET_ALL}\n")

    return final_users, run_mode, sheet_url
