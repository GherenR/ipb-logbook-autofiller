"""
bot/wizard.py
─────────────
Interactive CLI Wizard ramah pemula untuk pengguna pertama kali
atau saat menjalankan `python main.py --wizard`.
"""

import getpass
import json
from pathlib import Path
from typing import Any

from colorama import Fore, Style  # type: ignore

PLACEHOLDER_USERNAMES = {
    "",
    "your_nim_or_username",
    "nim_user1",
    "masukkan_username_atau_nim_ipb",
}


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
    while True:
        try:
            pwd = getpass.getpass(f"{Fore.CYAN}{label} (ketikan disembunyikan): {Style.RESET_ALL}")
        except (EOFError, Exception):
            pwd = input(f"{Fore.CYAN}{label}: {Style.RESET_ALL}")
        if pwd.strip():
            return pwd
        print(f"{Fore.YELLOW}  Password tidak boleh kosong, coba lagi.{Style.RESET_ALL}")


def run_interactive_wizard(
    activities: dict[str, Any],
    settings: dict[str, Any],
    users_path: Path,
) -> tuple[list[dict[str, Any]], str, str]:
    """
    Pandu pengguna mengisi kredensial & pilihan secara interaktif.
    Returns: (users_list, run_mode, sheet_url)
    """
    print(f"\n{Fore.CYAN}{'═' * 62}")
    print("   ✨ SETUP CEPAT — IPB LOGBOOK AUTO-FILLER v4.0")
    print(f"{'═' * 62}{Style.RESET_ALL}")
    print("  Tekan ENTER langsung pada pertanyaan ber-default [seperti ini]")
    print("  jika ingin memakai pengaturan bawaan.\n")

    # 1. Username & Password Portal IPB
    username = ""
    while not username:
        username = _prompt("1. Username / NIM Portal IPB")
        if not username:
            print(f"{Fore.YELLOW}  Username tidak boleh kosong.{Style.RESET_ALL}")

    password = _prompt_password("2. Password Portal IPB")
    display_name = _prompt("3. Nama panggilan (untuk tampilan log)", default=username)

    # 2. Pilih Aktivitas
    print(f"\n{Fore.CYAN}4. Pilih aktivitas yang ingin diisi:{Style.RESET_ALL}")
    print("   [1] OMB + 7 Habits (Keduanya)  [Default]")
    print("   [2] OMB (MPKMB) saja")
    print("   [3] 7 Habits saja")
    act_choice = _prompt("   Pilihan (1/2/3)", default="1")
    if act_choice == "2":
        chosen_activities = ["OMB"]
    elif act_choice == "3":
        chosen_activities = ["7Habits"]
    else:
        chosen_activities = [k for k in ("OMB", "7Habits") if k in activities] or list(activities.keys())

    # 3. Pembimbing IPB (dipakai jika aktivitas belum ada di portal)
    default_pembimbing = (
        activities.get("OMB", {}).get("pembimbing_ipb")
        or activities.get("7Habits", {}).get("pembimbing_ipb")
        or "Faturokhman"
    )
    pembimbing = _prompt(
        "5. Nama Dosen Pembimbing / PJK IPB (jika aktivitas belum dibuat)",
        default=default_pembimbing,
    )

    # 4. Sumber data logbook
    print(f"\n{Fore.CYAN}6. Sumber data isi logbook:{Style.RESET_ALL}")
    print("   [1] Data bawaan siap pakai (OMB & 7 Habits lokal)  [Default]")
    print("   [2] Link Google Sheet publik sendiri (Anyone with the link)")
    src_choice = _prompt("   Pilihan (1/2)", default="1")
    sheet_url = settings.get("google_sheet_url", "")
    if src_choice == "2":
        sheet_url = _prompt("   Paste link Google Sheet publik kamu")
    else:
        sheet_url = ""

    # 5. Mode eksekusi
    print(f"\n{Fore.CYAN}7. Mode jalankan:{Style.RESET_ALL}")
    print("   [1] LIVE — Isi & langsung simpan ke Student Portal  [Default]")
    print("   [2] DRY RUN — Simulasi saja (tidak klik simpan)")
    mode_choice = _prompt("   Pilihan (1/2)", default="1")
    run_mode = "dry_run" if mode_choice == "2" else "live"

    user_entry: dict[str, Any] = {
        "username": username,
        "password": password,
        "display_name": display_name,
        "activities": chosen_activities,
        "pembimbing_ipb": pembimbing,
    }

    # 6. Opsi simpan lokal
    save_ans = _prompt(
        "\nSimpan akun ini ke config/users.json lokal agar besok langsung jalan? (y/n)",
        default="y",
    ).lower()
    if save_ans in ("y", "ya", "yes"):
        users_path.parent.mkdir(parents=True, exist_ok=True)
        users_path.write_text(
            json.dumps([user_entry], indent=2, ensure_ascii=False) + "\n",
            encoding="utf-8",
        )
        print(
            f"{Fore.GREEN}  ✓ Tersimpan lokal di config/users.json "
            f"(file ini diabaikan Git & tidak dikirim ke mana pun).{Style.RESET_ALL}\n"
        )
    else:
        print(f"{Fore.GREEN}  ✓ Mode sekali jalan (password tidak disimpan ke file).{Style.RESET_ALL}\n")

    return [user_entry], run_mode, sheet_url
