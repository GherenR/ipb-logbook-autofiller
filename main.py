"""
main.py
═══════════════════════════════════════════════════════════════════════════════
IPB Student Portal — Logbook Kampus Merdeka Auto-Filler v4.0
Lintas OS (Windows / macOS / Linux) | Cepat | Multi-User | Auto-Create Aktivitas

Contoh pemakaian:
  python main.py                     → jalan otomatis (atau buka Wizard jika akun belum diisi)
  python main.py --wizard            → buka setup interaktif (NIM, password, pilihan aktivitas)
  python main.py --dry-run           → simulasi tanpa klik simpan
  python main.py --live              → isi & simpan langsung ke portal
  python main.py --activity OMB      → hanya proses OMB (atau 7Habits)
  python main.py --user "Nama"       → hanya proses user tertentu dari config/users.json
  python main.py --slow              → mode lebih pelan untuk koneksi internet lambat
  python main.py --sheet-url "URL"   → pakai Google Sheet publik sendiri
  python main.py --no-docs           → lewati upload foto dokumentasi
  python main.py --auto-close        → langsung tutup Chrome setelah selesai
═══════════════════════════════════════════════════════════════════════════════
"""

import argparse
import copy
import io
import json
import logging
import random
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

# Pastikan output UTF-8 aman di Windows CMD/PowerShell, macOS, & Linux
if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
elif hasattr(sys.stdout, "buffer"):
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

from colorama import Fore, Style, init as colorama_init  # type: ignore

colorama_init(autoreset=True)

BASE_DIR = Path(__file__).resolve().parent
LOGS_DIR = BASE_DIR / "logs"


def setup_logging() -> Path:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    log_file = LOGS_DIR / "logbook_bot.log"
    log_format = "%(asctime)s %(levelname)-8s [%(threadName)s] %(message)s"
    logging.basicConfig(
        level=logging.INFO,
        format=log_format,
        datefmt="%H:%M:%S",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(log_file, encoding="utf-8"),
        ],
    )
    return log_file


LOG_FILE = setup_logging()
log = logging.getLogger(__name__)


# ─── Load Configs ─────────────────────────────────────────────────────────────


def load_json(path: Path, required: bool = True, allow_corrupt: bool = False) -> Any:
    if not path.exists():
        if not required:
            return None
        log.error(f"[Config] File tidak ditemukan: {path}")
        sys.exit(1)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        log.error(f"[Config] File JSON tidak valid ({path.name}): baris {e.lineno}, kolom {e.colno}: {e.msg}")
        if allow_corrupt:
            log.warning(f"[Config] Mengabaikan {path.name} yang rusak dan membuka Wizard setup ulang...")
            return None
        sys.exit(1)


def resolve_user_pembimbing(user_config: dict[str, Any], act_key: str, default_pembimbing: str) -> str:
    """
    Tentukan nama Dosen Pembimbing IPB per aktivitas:
      1. Cek `pembimbing_ipb_by_activity[act_key]` (mendukung OMB=Faturokhman & 7Habits=custom)
      2. Fallback ke `pembimbing_ipb` lama jika diset manual di users.json
      3. Fallback ke default dari config/activities.json
    """
    by_act = user_config.get("pembimbing_ipb_by_activity")
    if isinstance(by_act, dict):
        val = str(by_act.get(act_key, "") or "").strip()
        if val:
            return val
    legacy = str(user_config.get("pembimbing_ipb", "") or "").strip()
    return legacy or default_pembimbing


DEFAULT_PARTICIPANT_ACTIVITIES = ("OMB", "7Habits")

ACTIVITY_CLI_ALIASES = {
    "omb": "OMB",
    "7habits": "7Habits",
    "7-habits": "7Habits",
    "mpkmb_pjk": "MPKMB_PJK",
    "mpkmb-pjk": "MPKMB_PJK",
    "pjk": "MPKMB_PJK",
    "convert-mpkmb": "MPKMB_PJK",
    "convert_mpkmb": "MPKMB_PJK",
}


def resolve_user_jabatan(user_config: dict[str, Any], act_key: str, default_jabatan: str) -> str:
    """Tentukan Jabatan Saya per aktivitas (mendukung override MPKMB_PJK di users.json)."""
    by_act = user_config.get("jabatan_by_activity")
    if isinstance(by_act, dict):
        val = str(by_act.get(act_key, "") or "").strip()
        if val:
            return val
    legacy = str(user_config.get("jabatan_text", "") or "").strip()
    return legacy or default_jabatan


def resolve_activity_cli_key(raw_arg: str, activities: dict[str, Any]) -> Optional[str]:
    """Cocokkan argumen `--activity` secara case-insensitive + alias ramah (mis. `pjk` -> `MPKMB_PJK`)."""
    cleaned = (raw_arg or "").strip().lower()
    if not cleaned:
        return None
    aliased = ACTIVITY_CLI_ALIASES.get(cleaned)
    if aliased and aliased in activities:
        return aliased
    return next((k for k in activities if k.lower() == cleaned), None)


def load_all_configs() -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    users_raw = load_json(BASE_DIR / "config" / "users.json", required=False, allow_corrupt=True)
    users: list[dict[str, Any]] = users_raw if isinstance(users_raw, list) else []
    activities: dict[str, Any] = load_json(BASE_DIR / "config" / "activities.json", required=True)
    settings: dict[str, Any] = load_json(BASE_DIR / "config" / "settings.json", required=True)
    return users, activities, settings


# ─── Per-User Worker ──────────────────────────────────────────────────────────


def run_user_worker(
    user_config: dict[str, Any],
    activity_keys: list[str],
    activities: dict[str, Any],
    settings: dict[str, Any],
    window_pos: tuple[int, int],
    run_mode: str,
    sheet_url: str,
    slow_mode: bool,
    no_docs: bool,
    auto_cert: bool,
    keep_open: bool,
    active_browsers: list[Any],
    browsers_lock: threading.Lock,
) -> dict[str, Any]:
    """Jalankan satu browser Chrome untuk satu user, proses semua aktivitas yang dipilih."""
    from bot.browser import BotBrowser
    from bot.data_loader import load_activity_rows
    from bot.form_filler import FormFiller
    from bot.navigator import Navigator

    display_name = user_config.get("display_name", user_config.get("username", "?"))
    result: dict[str, Any] = {
        "user": display_name,
        "success": True,
        "activities": {},
        "errors": [],
    }

    start_from_row = int(settings.get("start_from_row", 1))

    # 1. Muat semua data logbook SEBELUM membuka browser (cepat & fail-fast)
    loaded_data: dict[str, list[dict[str, str]]] = {}
    for key in activity_keys:
        act = activities.get(key)
        if not act:
            log.warning(f"[{display_name}] Aktivitas '{key}' tidak dikenal di config/activities.json")
            continue
        rows = load_activity_rows(
            activity_config=act,
            base_dir=BASE_DIR,
            sheet_url=sheet_url,
            start_from_row=start_from_row,
        )
        if rows:
            loaded_data[key] = rows
        else:
            log.warning(f"[{display_name}] Data untuk '{key}' kosong, dilewati.")

    if not loaded_data:
        msg = "Tidak ada data logbook yang bisa diproses."
        log.error(f"[{display_name}] {msg}")
        result["success"] = False
        result["errors"].append(msg)
        return result

    browser = BotBrowser(
        user_config=user_config,
        settings=settings,
        window_pos=window_pos,
        slow_mode=slow_mode,
    )

    try:
        browser.start()
        filler = FormFiller(browser, base_dir=BASE_DIR)
        navigator = Navigator(browser, form_filler=filler)

        # 2. Login
        if not navigator.login():
            result["success"] = False
            result["errors"].append("Login gagal")
            return result

        # 3. Proses setiap aktivitas
        for act_idx, act_key in enumerate(activity_keys):
            if act_key not in loaded_data:
                continue

            act_config = copy.deepcopy(activities[act_key])
            act_config["pembimbing_ipb"] = resolve_user_pembimbing(
                user_config, act_key, str(act_config.get("pembimbing_ipb", "Faturokhman"))
            )
            act_config["jabatan_text"] = resolve_user_jabatan(
                user_config, act_key, str(act_config.get("jabatan_text", "Peserta"))
            )

            act_name = act_config.get("nama_kegiatan", act_key)
            rows = loaded_data[act_key]
            upload_docs = bool(act_config.get("upload_docs", True)) and not no_docs
            docs_folder = act_config.get("docs_base_folder")

            log.info(f"[{display_name}] ═══ Aktivitas: {act_name} ═══")

            if not navigator.go_to_aktivitas_page():
                result["activities"][act_key] = {"success": False, "reason": "Gagal buka halaman Aktivitas"}
                result["success"] = False
                continue

            cert_mode = "auto" if auto_cert else str(user_config.get("cert_mode", "manual") or "manual")
            logbook_url = navigator.find_or_create_activity(act_config, run_mode, cert_mode=cert_mode)
            if not logbook_url:
                if run_mode != "live":
                    result["activities"][act_key] = {
                        "success": True,
                        "berhasil": 0,
                        "gagal": 0,
                        "baris_gagal": [],
                        "catatan": "Dry-run form tambah aktivitas selesai (tidak di-submit)",
                    }
                    continue
                msg = f"Aktivitas '{act_name}' belum berhasil dibuat / URL logbook tidak ditemukan"
                log.error(f"[{display_name}] {msg}")
                result["activities"][act_key] = {"success": False, "reason": msg}
                result["success"] = False
                continue

            if not navigator.go_to_logbook(logbook_url):
                result["activities"][act_key] = {"success": False, "reason": "Gagal buka halaman Logbook"}
                result["success"] = False
                continue

            # Hitung frekuensi per tanggal agar skip duplikat akurat untuk hari dengan >1 kegiatan
            date_counts: dict[str, int] = {}
            for r in rows:
                t = r.get("Tanggal", "").strip()
                date_counts[t] = date_counts.get(t, 0) + 1

            existing_dates = navigator.get_existing_logbook_dates()
            total = len(rows)
            success_count = 0
            skipped_count = 0
            fail_count = 0
            failed_rows: list[int] = []
            can_add_logbook = filler.has_tambah_logbook_button()

            log.info(f"[{display_name}] Memproses {total} entri logbook untuk '{act_name}'...")

            locked_notice = ""
            for idx, row_dict in enumerate(rows):
                tanggal = row_dict.get("Tanggal", "").strip()
                jam_mulai = filler.format_time(row_dict.get("Jam Mulai", "").strip())
                entry_key = f"{tanggal}_{jam_mulai}"

                already_filled = entry_key in existing_dates or (
                    tanggal in existing_dates and date_counts.get(tanggal, 0) == 1
                )
                if already_filled:
                    log.info(
                        f"[{display_name}]    [Skip] Baris {idx + start_from_row}: "
                        f"{tanggal} ({jam_mulai}) sudah ada di portal"
                    )
                    skipped_count += 1
                    continue

                if not can_add_logbook:
                    locked_notice = (
                        f"Aktivitas sudah difinalisasi/terkunci di portal (tombol + Tambah tidak tersedia; "
                        f"{skipped_count} entri cocok sudah ada)"
                    )
                    log.warning(f"[{display_name}] {locked_notice}")
                    break

                # Isi + submit dengan auto-retry 1x jika gagal sementara
                entry_ok = False
                for attempt in (1, 2):
                    if attempt == 2:
                        log.warning(f"[{display_name}]    [Retry] Mengulang entri {idx + 1}...")
                        browser.short_pause()

                    ok_fill = filler.fill_logbook_entry(
                        row=row_dict,
                        index=idx,
                        upload_docs=upload_docs,
                        docs_folder=docs_folder,
                        tipe_penyelenggaraan=act_config.get("tipe_penyelenggaraan", "Hybrid"),
                    )
                    if not ok_fill:
                        continue

                    if filler.submit_logbook_entry(idx, run_mode):
                        entry_ok = True
                        break

                if entry_ok:
                    success_count += 1
                    existing_dates.add(entry_key)
                else:
                    fail_count += 1
                    failed_rows.append(idx + start_from_row)

                if idx < total - 1:
                    browser.sleep()

            if fail_count > 0:
                result["success"] = False

            act_summary: dict[str, Any] = {
                "success": fail_count == 0,
                "berhasil": success_count,
                "dilewati": skipped_count,
                "gagal": fail_count,
                "baris_gagal": failed_rows,
            }
            if locked_notice:
                act_summary["catatan"] = locked_notice
            result["activities"][act_key] = act_summary
            log.info(
                f"[{display_name}] '{act_name}' selesai: "
                f"{success_count} baru, {skipped_count} sudah ada, {fail_count} gagal"
            )

            if act_idx < len(activity_keys) - 1:
                browser.sleep(0.8, 1.5)

        log.info(f"[{display_name}] Semua aktivitas selesai diproses!")

    except Exception as e:
        import traceback
        from selenium.common.exceptions import InvalidSessionIdException, NoSuchWindowException

        if isinstance(e, (InvalidSessionIdException, NoSuchWindowException)):
            msg = (
                "Jendela Chrome ditutup sebelum proses selesai. "
                "Tenang — kamu bisa menjalankan ulang program kapan saja, "
                "entri yang sudah tersimpan akan otomatis dilewati (tidak dobel)."
            )
            log.warning(f"[{display_name}] {msg}")
            result["success"] = False
            result["errors"].append(msg)
        else:
            log.error(f"[{display_name}] Error runtime: {type(e).__name__}: {e}")
            log.debug(traceback.format_exc())
            result["success"] = False
            result["errors"].append(f"{type(e).__name__}: {e}")
    finally:
        # Jika mode tahan browser aktif, serahkan ke main thread (TIDAK hang di worker!)
        if keep_open and browser.driver is not None:
            with browsers_lock:
                active_browsers.append(browser)
        else:
            browser.quit()

    return result


# ─── Banner & Laporan Akhir ───────────────────────────────────────────────────


def print_banner(users: list[dict[str, Any]], activity_keys: list[str], run_mode: str, slow_mode: bool, sheet_url: str) -> None:
    mode_color = Fore.GREEN if run_mode == "live" else Fore.YELLOW
    speed_label = "LAMBAT (--slow)" if slow_mode else "CEPAT & AMAN"
    data_label = "Google Sheet Publik" if sheet_url else "CSV Lokal (data/omb.csv, data/7habits.csv, data/mpkmb_pjk.csv)"

    print(f"\n{Fore.CYAN}{'=' * 64}")
    print("   IPB Logbook Kampus Merdeka — Auto Filler v4.0")
    print(f"{'=' * 64}{Style.RESET_ALL}")
    print(f"  Mode      : {mode_color}{run_mode.upper()}{Style.RESET_ALL}  |  Kecepatan: {speed_label}")
    print(f"  Data      : {data_label}")
    account_labels = ", ".join(str(u.get("display_name") or u.get("username", "?")) for u in users)
    print(f"  Akun      : {len(users)} ({account_labels})")
    print(f"  Aktivitas : {', '.join(activity_keys)}")
    print(f"  Waktu     : {datetime.now().strftime('%d/%m/%Y %H:%M:%S')}")
    print(f"{Fore.CYAN}{'=' * 64}{Style.RESET_ALL}\n")


def print_report(results: list[dict[str, Any]]) -> None:
    print(f"\n{Fore.CYAN}{'=' * 64}")
    print("                        LAPORAN AKHIR")
    print(f"{'=' * 64}{Style.RESET_ALL}\n")

    for r in results:
        user = r.get("user", "?")
        status = f"{Fore.GREEN}[SUKSES]{Style.RESET_ALL}" if r.get("success") else f"{Fore.RED}[ADA KENDALA]{Style.RESET_ALL}"
        print(f"  {Fore.CYAN}{user}{Style.RESET_ALL}: {status}")
        for act_key, act_r in r.get("activities", {}).items():
            if "reason" in act_r:
                print(f"    [{act_key}] {Fore.RED}Gagal: {act_r['reason']}{Style.RESET_ALL}")
            elif "catatan" in act_r:
                print(f"    [{act_key}] {Fore.YELLOW}{act_r['catatan']}{Style.RESET_ALL}")
            else:
                baru = act_r.get("berhasil", 0)
                skip = act_r.get("dilewati", 0)
                gagal = act_r.get("gagal", 0)
                baris_gagal = act_r.get("baris_gagal", [])
                line = f"    [{act_key}] {baru} diisi baru, {skip} sudah ada, {gagal} gagal"
                if baris_gagal:
                    line += f" | Baris gagal: {baris_gagal}"
                print(line)
        for err in r.get("errors", []):
            print(f"    {Fore.RED}Error: {err}{Style.RESET_ALL}")
        print()

    print(f"{Fore.CYAN}{'=' * 64}{Style.RESET_ALL}")
    print(f"  Log lengkap: {LOG_FILE}\n")


# ─── CLI Arguments ────────────────────────────────────────────────────────────


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="IPB Logbook Kampus Merdeka Auto-Filler v4.0 (OMB & 7 Habits)"
    )
    parser.add_argument("--wizard", action="store_true", help="Buka panduan setup interaktif")
    parser.add_argument("--dry-run", action="store_true", help="Simulasi — form diisi tanpa klik simpan")
    parser.add_argument("--live", action="store_true", help="Mode live — isi dan simpan ke portal")
    parser.add_argument("--user", type=str, default=None, help="Filter 1 user tertentu dari config/users.json")
    parser.add_argument("--activity", type=str, default=None, help="Proses 1 aktivitas saja (OMB, 7Habits, atau pjk / MPKMB_PJK)")
    parser.add_argument("--slow", action="store_true", help="Mode pelan untuk koneksi internet lambat")
    parser.add_argument("--sheet-url", type=str, default=None, help="Link Google Sheet publik (Anyone with the link)")
    parser.add_argument("--no-docs", action="store_true", help="Lewati upload foto dokumentasi")
    parser.add_argument("--auto-cert", action="store_true", help="Otomatis pakai foto dokumentasi sementara untuk Dokumen Pendukung (tanpa pause pilih sertifikat)")
    parser.add_argument("--auto-close", action="store_true", help="Langsung tutup Chrome setelah selesai")
    return parser.parse_args()


# ─── Main ─────────────────────────────────────────────────────────────────────


def main() -> None:
    from bot.wizard import needs_wizard, run_interactive_wizard, run_quick_menu

    args = parse_args()
    users, activities, settings = load_all_configs()

    users_path = BASE_DIR / "config" / "users.json"
    sheet_url = args.sheet_url if args.sheet_url is not None else str(settings.get("google_sheet_url", "") or "")
    run_mode: Optional[str] = "dry_run" if args.dry_run else ("live" if args.live else None)

    has_cli_overrides = any(
        [args.dry_run, args.live, args.user, args.activity, args.auto_close, args.sheet_url is not None]
    )

    # Jalankan Wizard jika diminta atau config/users.json belum disiapkan / rusak
    if args.wizard or needs_wizard(users):
        users, wizard_mode, wizard_sheet = run_interactive_wizard(activities, settings, users_path)
        if run_mode is None:
            run_mode = wizard_mode
        if args.sheet_url is None and wizard_sheet:
            sheet_url = wizard_sheet
    elif not has_cli_overrides and sys.stdin.isatty():
        # Pengguna sudah pernah jalankan -> tampilkan Menu Cepat 1 tombol (Enter = langsung jalan!)
        users, menu_mode, menu_sheet = run_quick_menu(users, activities, settings, users_path)
        if run_mode is None and menu_mode:
            run_mode = menu_mode
        if args.sheet_url is None and menu_sheet:
            sheet_url = menu_sheet

    if run_mode is None:
        run_mode = str(settings.get("run_mode", "live"))

    if args.user:
        users = [
            u for u in users
            if args.user.lower() in (str(u.get("display_name", "")) + " " + str(u.get("username", ""))).lower()
        ]
        if not users:
            log.error(f"User '{args.user}' tidak ditemukan di config/users.json")
            sys.exit(1)

    default_activity_keys = [k for k in DEFAULT_PARTICIPANT_ACTIVITIES if k in activities] or list(activities.keys())

    if args.activity:
        matched_key = resolve_activity_cli_key(args.activity, activities)
        if not matched_key:
            log.error(
                f"Aktivitas '{args.activity}' tidak dikenal. "
                f"Pilihan tersedia: {', '.join(activities.keys())} (alias: pjk, mpkmb-pjk, convert-mpkmb)"
            )
            sys.exit(1)
        activity_keys = [matched_key]
        banner_activities = [matched_key]
    else:
        activity_keys = default_activity_keys
        banner_activities = []
        for u in users:
            u_acts = u.get("activities") or default_activity_keys
            for k in u_acts:
                if k in activities and k not in banner_activities:
                    banner_activities.append(k)
        if not banner_activities:
            banner_activities = default_activity_keys

    slow_mode = bool(args.slow or settings.get("speed_mode") == "slow")
    keep_open = bool(settings.get("keep_browser_open", True)) and not args.auto_close

    print_banner(users, banner_activities, run_mode, slow_mode, sheet_url)

    window_positions = settings.get(
        "window_positions", [[0, 0], [680, 0], [1360, 0], [0, 420], [680, 420]]
    )
    max_parallel = max(1, int(settings.get("max_parallel_users", 5)))
    max_workers = min(len(users), max_parallel)

    results: list[dict[str, Any]] = []
    results_lock = threading.Lock()
    active_browsers: list[Any] = []
    browsers_lock = threading.Lock()

    def worker_wrapper(user: dict[str, Any], win_pos: tuple[int, int], idx: int) -> dict[str, Any]:
        user_acts = user.get("activities") or activity_keys
        if args.activity:
            user_acts = activity_keys
        else:
            user_acts = [k for k in user_acts if k in activities] or activity_keys

        if idx > 0:
            time.sleep(random.uniform(1.0, 2.0) * idx)

        res = run_user_worker(
            user_config=user,
            activity_keys=user_acts,
            activities=activities,
            settings=settings,
            window_pos=win_pos,
            run_mode=run_mode,
            sheet_url=sheet_url,
            slow_mode=slow_mode,
            no_docs=args.no_docs,
            auto_cert=args.auto_cert,
            keep_open=keep_open,
            active_browsers=active_browsers,
            browsers_lock=browsers_lock,
        )
        with results_lock:
            results.append(res)
        return res

    try:
        with ThreadPoolExecutor(max_workers=max_workers, thread_name_prefix="User") as executor:
            futures = {
                executor.submit(
                    worker_wrapper,
                    user,
                    tuple(window_positions[i % len(window_positions)]),
                    i,
                ): user
                for i, user in enumerate(users)
            }
            for future in as_completed(futures):
                user = futures[future]
                name = user.get("display_name", user.get("username", "?"))
                try:
                    future.result()
                except Exception as e:
                    log.error(f"[{name}] Worker exception: {e}")
                    with results_lock:
                        results.append({"user": name, "success": False, "errors": [str(e)], "activities": {}})

        print_report(results)

        if active_browsers:
            print(
                f"{Fore.GREEN}[QC] {len(active_browsers)} jendela Chrome tetap terbuka agar kamu bisa cek hasil."
                f"\n     Tekan ENTER di sini kapan saja untuk menutup semua browser...{Style.RESET_ALL}"
            )
            try:
                input()
            except (KeyboardInterrupt, EOFError):
                pass
    except KeyboardInterrupt:
        print(f"\n{Fore.YELLOW}Dihentikan oleh pengguna (Ctrl+C). Menutup browser...{Style.RESET_ALL}")
    finally:
        for b in active_browsers:
            b.quit()


if __name__ == "__main__":
    main()
