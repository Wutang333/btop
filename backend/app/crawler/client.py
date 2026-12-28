import time
import urllib.request
from pathlib import Path

DEFAULT_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ja,en;q=0.9",
}

REF_URLS = {
    "top": "https://w.atwiki.jp/battle-operation2/",
    "enhance_detail": "https://w.atwiki.jp/battle-operation2/pages/1365.html",
    "custom_parts": "https://w.atwiki.jp/battle-operation2/pages/263.html",
    "damage_calc": "https://w.atwiki.jp/battle-operation2/pages/83.html",
    "ext_skill": "https://w.atwiki.jp/battle-operation2/pages/1354.html",
}


class AtwikiClient:
    def __init__(self, cache_dir: Path, delay_sec: float = 0.8):
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.delay_sec = delay_sec
        self._last_fetch_at = 0.0

    def fetch_html(self, cache_name: str, url: str, force_refresh: bool = False) -> str:
        cache_path = self.cache_dir / f"{cache_name}.html"
        if cache_path.exists() and not force_refresh:
            return cache_path.read_text(encoding="utf-8")

        elapsed = time.monotonic() - self._last_fetch_at
        if self._last_fetch_at > 0 and elapsed < self.delay_sec:
            time.sleep(self.delay_sec - elapsed)

        req = urllib.request.Request(url, headers=DEFAULT_HEADERS)
        with urllib.request.urlopen(req, timeout=25) as resp:
            raw = resp.read()
            charset = resp.headers.get_content_charset() or "utf-8"
            html = raw.decode(charset, errors="replace")
        self._last_fetch_at = time.monotonic()
        cache_path.write_text(html, encoding="utf-8")
        return html
