import hashlib
import json
import sys
import time
from datetime import datetime
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"


def log(message: str) -> None:
    timestamp = datetime.now().strftime("%H:%M:%S")
    print(f"[{timestamp}] {message}", flush=True)


def load_config() -> dict:
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(f"Config file not found: {CONFIG_PATH}")
    with CONFIG_PATH.open("r", encoding="utf-8") as f:
        return json.load(f)


def load_replied(path: Path) -> set[str]:
    if not path.exists():
        return set()
    try:
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data) if isinstance(data, list) else set()
    except (json.JSONDecodeError, OSError):
        return set()


def save_replied(path: Path, replied: set[str]) -> None:
    with path.open("w", encoding="utf-8") as f:
        json.dump(sorted(replied), f, ensure_ascii=False, indent=2)


def make_message_id(text: str, author_or_meta: str = "") -> str:
    raw = f"{author_or_meta}::{text.strip()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def contains_keyword(text: str, keywords: list[str], case_sensitive: bool) -> str | None:
    haystack = text if case_sensitive else text.lower()
    for kw in keywords:
        needle = kw if case_sensitive else kw.lower()
        if needle and needle in haystack:
            return kw
    return None


def reply_to_message(page: Page, msg_locator, reply_text: str) -> bool:
    """Hover over a message, click Reply/Quote, type reply_text, and send."""
    try:
        msg_locator.scroll_into_view_if_needed(timeout=3000)
        msg_locator.hover(timeout=3000)
        page.wait_for_timeout(300)

        reply_btn = msg_locator.locator(
            'button[aria-label*="Reply" i], '
            'button[aria-label*="Yanıtla" i], '
            'button[data-tid="message-reply-button"]'
        ).first

        if reply_btn.count() == 0:
            # Fallback: look for a Reply button in the parent thread/post container
            parent = msg_locator.locator("xpath=ancestor::div[contains(@data-tid, 'thread') or @role='listitem'][1]")
            reply_btn = parent.locator(
                'button[aria-label*="Reply" i], '
                'button[aria-label*="Yanıtla" i]'
            ).first

        if reply_btn.count() == 0:
            return False

        reply_btn.click(timeout=3000)
        page.wait_for_timeout(400)

        textbox = page.locator(
            '[data-tid="ckeditor"][contenteditable="true"], '
            'div[role="textbox"][contenteditable="true"]'
        ).last
        textbox.wait_for(state="visible", timeout=5000)
        textbox.click()
        textbox.fill(reply_text)
        page.wait_for_timeout(200)
        textbox.press("Enter")
        return True
    except Exception as exc:
        log(f"Yanıt gönderilirken hata: {exc}")
        return False


def scan_and_reply(page: Page, config: dict, replied: set[str], replied_path: Path) -> None:
    keywords = config.get("keywords", [])
    reply_text = config.get("reply_text", "kt")
    reply_delay_ms = max(0, int(config.get("reply_delay_ms", 0)))
    case_sensitive = bool(config.get("case_sensitive", False))

    messages = page.locator(
        '[data-tid="chat-pane-message"], '
        '[data-tid="channel-pane-message"], '
        '[data-tid="message-body-content"]'
    )
    count = messages.count()
    if count == 0:
        return

    # Check the most recent 15 messages to keep polling fast
    start_idx = max(0, count - 15)
    for i in range(start_idx, count):
        msg = messages.nth(i)
        try:
            text = msg.inner_text(timeout=1500).strip()
        except Exception:
            continue

        if not text:
            continue

        matched_kw = contains_keyword(text, keywords, case_sensitive)
        if not matched_kw:
            continue

        msg_id = make_message_id(text)
        if msg_id in replied:
            continue

        log(f"Anahtar kelime yakalandı ('{matched_kw}'): {text[:60]!r}")
        if reply_delay_ms > 0:
            log(f"Yanıt için {reply_delay_ms} ms bekleniyor...")
            page.wait_for_timeout(reply_delay_ms)
        if reply_to_message(page, msg, reply_text):
            replied.add(msg_id)
            save_replied(replied_path, replied)
            log(f"Alıntılanarak '{reply_text}' yanıtı gönderildi.")
        else:
            log("Mesaj bulundu ancak yanıtla (Reply) butonu tetiklenemedi.")


def main() -> None:
    config = load_config()
    profile_dir = (BASE_DIR / config.get("user_data_dir", "./browser_profile")).resolve()
    replied_path = (BASE_DIR / config.get("replied_log_file", "./replied_messages.json")).resolve()
    replied = load_replied(replied_path)

    interval = max(2, int(config.get("check_interval_seconds", 5)))
    teams_url = config.get("teams_url", "https://teams.microsoft.com")
    cdp_url = (config.get("cdp_url") or "").strip()
    headless = bool(config.get("headless", False))

    log("Teams Reply Bot başlatılıyor...")
    log(f"Anahtar kelimeler: {config.get('keywords', [])} | Yanıt: '{config.get('reply_text', 'kt')}'")

    with sync_playwright() as p:
        if cdp_url:
            log(f"Masaüstü uygulamasına CDP ile bağlanılıyor: {cdp_url}")
            browser = p.chromium.connect_over_cdp(cdp_url)
            context = browser.contexts[0]
            page = context.pages[0] if context.pages else context.new_page()
            close_on_exit = False
        else:
            context = p.chromium.launch_persistent_context(
                user_data_dir=str(profile_dir),
                headless=headless,
                viewport={"width": 1280, "height": 800},
            )
            page = context.pages[0] if context.pages else context.new_page()
            page.goto(teams_url, wait_until="domcontentloaded")
            close_on_exit = True

        log("Teams hazır. Dinlemek istediğiniz ekip kanalını/sohbeti açın.")
        log("Dinleme aktif. Durdurmak için Ctrl+C yapabilirsiniz.")

        try:
            while True:
                scan_and_reply(page, config, replied, replied_path)
                time.sleep(interval)
        except KeyboardInterrupt:
            log("Bot kullanıcı tarafından durduruldu.")
        finally:
            if close_on_exit:
                context.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as err:
        log(f"Kritik hata: {err}")
        sys.exit(1)
