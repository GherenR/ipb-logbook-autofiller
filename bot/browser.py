"""
bot/browser.py
──────────────
Cross-platform Chrome WebDriver controller (Windows, macOS Intel/Apple Silicon, Linux)
menggunakan Selenium 4 built-in Selenium Manager + CDP anti-detection patch.
"""

import logging
import platform
import random
import shutil
import tempfile
import threading
import time
from typing import Any, Optional

from selenium import webdriver
from selenium.common.exceptions import WebDriverException
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait

log = logging.getLogger(__name__)

# Lock agar paralel multi-user tidak berebut cache Selenium Manager saat startup
_DRIVER_INIT_LOCK = threading.Lock()

WINDOW_SIZES = [
    (1366, 820),
    (1400, 860),
    (1280, 780),
]


class BotBrowser:
    """
    Chrome browser controller lintas OS dengan profil temp unik per akun.
    Bisa dipakai dengan context manager (`with BotBrowser(...) as browser:`)
    atau dikelola manual (untuk fitur tahan browser QC setelah laporan akhir).
    """

    def __init__(
        self,
        user_config: dict[str, Any],
        settings: dict[str, Any],
        window_pos: tuple[int, int] = (0, 0),
        wait_timeout: int = 15,
        slow_mode: bool = False,
    ):
        self.user_config = user_config
        self.settings = settings
        self.window_pos = window_pos
        self.wait_timeout = wait_timeout
        self.slow_mode = slow_mode or (settings.get("speed_mode", "fast") == "slow")
        self.driver: Optional[Any] = None
        self.wait: Optional[WebDriverWait] = None
        self._temp_profile_dir: Optional[str] = None
        self.select_all_key = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL

    def __enter__(self) -> "BotBrowser":
        self.start()
        return self

    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        self.quit()

    def start(self) -> Any:
        """Inisialisasi Chrome WebDriver via Selenium 4 Selenium Manager."""
        if self.driver is not None:
            return self.driver

        self.driver = self._init_driver()
        self.wait = WebDriverWait(self.driver, self.wait_timeout)
        return self.driver

    def _init_driver(self) -> Any:
        username = self.user_config.get("username", "user")
        safe_user = "".join(c for c in str(username) if c.isalnum() or c in ("_", "-"))[:24] or "user"
        self._temp_profile_dir = tempfile.mkdtemp(prefix=f"ipb_logbook_{safe_user}_")

        options = Options()
        options.add_argument(f"--user-data-dir={self._temp_profile_dir}")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--ignore-certificate-errors")
        options.add_argument("--disable-notifications")
        options.add_argument("--disable-popup-blocking")
        options.add_argument("--log-level=3")
        options.add_experimental_option("excludeSwitches", ["enable-automation", "enable-logging"])
        options.add_experimental_option("useAutomationExtension", False)

        # Hindari prompt "Save password" & autofill mengganggu klik
        options.add_experimental_option(
            "prefs",
            {
                "credentials_enable_service": False,
                "profile.password_manager_enabled": False,
                "profile.default_content_setting_values.notifications": 2,
            },
        )

        w, h = random.choice(WINDOW_SIZES)
        options.add_argument(f"--window-size={w},{h}")

        # Eager loading mempercepat navigasi tanpa menunggu aset dekoratif yang lambat
        options.page_load_strategy = "normal"

        display_name = self.user_config.get("display_name", username)
        log.info(f"[Browser:{display_name}] Membuka Google Chrome...")

        try:
            with _DRIVER_INIT_LOCK:
                driver = webdriver.Chrome(options=options)
        except WebDriverException as exc:
            self._cleanup_profile()
            raise RuntimeError(
                "Gagal membuka Google Chrome!\n"
                "Pastikan Google Chrome sudah terinstall di laptop kamu: https://www.google.com/chrome/\n"
                f"Detail teknis: {exc.msg or exc}"
            ) from exc
        except Exception as exc:
            self._cleanup_profile()
            raise RuntimeError(f"Gagal inisialisasi browser Chrome: {exc}") from exc

        # Sembunyikan tanda webdriver secara halus via CDP
        try:
            driver.execute_cdp_cmd(
                "Page.addScriptToEvaluateOnNewDocument",
                {
                    "source": (
                        "Object.defineProperty(navigator, 'webdriver', {get: () => undefined});"
                        "Object.defineProperty(navigator, 'languages', {get: () => ['id-ID', 'id', 'en-US', 'en']});"
                    )
                },
            )
        except Exception as exc:
            log.debug(f"[Browser:{display_name}] CDP stealth skip: {exc}")

        try:
            x, y = self.window_pos
            driver.set_window_position(x, y)
            driver.set_window_size(w, h)
        except Exception:
            pass

        try:
            driver.execute_script("window.focus();")
        except Exception:
            pass

        log.info(f"[Browser:{display_name}] Chrome siap ({platform.system()})")
        return driver

    def quit(self) -> None:
        """Tutup browser dan hapus folder profil sementara."""
        if self.driver is not None:
            try:
                self.driver.quit()
            except Exception:
                pass
            self.driver = None
        self._cleanup_profile()

    def _cleanup_profile(self) -> None:
        if self._temp_profile_dir:
            shutil.rmtree(self._temp_profile_dir, ignore_errors=True)
            self._temp_profile_dir = None

    def sleep(self, mn: Optional[float] = None, mx: Optional[float] = None) -> None:
        """Jeda adaptif sesuai profil kecepatan (fast vs slow)."""
        if mn is None:
            mn = 1.5 if self.slow_mode else float(self.settings.get("delay_min", 0.5))
        if mx is None:
            mx = 3.0 if self.slow_mode else float(self.settings.get("delay_max", 1.2))
        if self.slow_mode and mn < 1.0:
            mn *= 1.8
            mx *= 1.8
        if mx < mn:
            mx = mn
        time.sleep(random.uniform(mn, mx))

    def short_pause(self) -> None:
        """Jeda sangat singkat untuk stabilisasi UI setelah aksi DOM."""
        if self.slow_mode:
            time.sleep(random.uniform(0.35, 0.65))
        else:
            time.sleep(random.uniform(0.12, 0.25))

    def human_type(self, element, text: str) -> None:
        """Ketik teks dengan ritme cepat/natural (hanya untuk field sensitif seperti login)."""
        if not self.slow_mode:
            element.send_keys(text)
            return
        for char in text:
            element.send_keys(char)
            time.sleep(random.uniform(0.02, 0.06))
