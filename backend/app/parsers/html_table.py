import re
import unicodedata
from bs4 import BeautifulSoup, Tag


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFKC", text or "").strip()


def normalize_level(text: str) -> int | None:
    norm = normalize_text(text)
    m = re.search(r"(?:LV|Lv|lv)\s*(\d+)", norm)
    if m:
        return int(m.group(1))
    m2 = re.fullmatch(r"\d+", norm)
    if m2:
        return int(m2.group(0))
    return None


def parse_rarity(text: str) -> int | None:
    stars = text.count("☆") + text.count("★")
    return stars if stars > 0 else None


def expand_table(table: Tag) -> list[list[str]]:
    """Expand rowspan/colspan cells into a rectangular list of stripped text rows."""
    grid: list[list[str]] = []
    occupied: dict[tuple[int, int], str] = {}
    for r_idx, tr in enumerate(table.find_all("tr")):
        cells = tr.find_all(["th", "td"], recursive=False)
        row: list[str] = []
        c_idx = 0
        for cell in cells:
            while (r_idx, c_idx) in occupied:
                row.append(occupied.pop((r_idx, c_idx)))
                c_idx += 1
            text = cell.get_text(" ", strip=True)
            try:
                rowspan = max(1, int(cell.get("rowspan") or 1))
            except ValueError:
                rowspan = 1
            try:
                colspan = max(1, int(cell.get("colspan") or 1))
            except ValueError:
                colspan = 1
            for dc in range(colspan):
                row.append(text)
                for dr in range(1, rowspan):
                    occupied[(r_idx + dr, c_idx + dc)] = text
            c_idx += colspan
        while (r_idx, c_idx) in occupied:
            row.append(occupied.pop((r_idx, c_idx)))
            c_idx += 1
        grid.append(row)
    return grid


def find_table_after_heading(
    soup: BeautifulSoup,
    heading_ids: list[str] | None = None,
    heading_texts: list[str] | None = None,
    tags: tuple[str, ...] = ("h2", "h3", "h4"),
) -> Tag | None:
    """Locate a table robustly using stable heading ID first, then heading text."""
    for hid in heading_ids or []:
        el = soup.find(id=hid)
        if el is not None:
            tbl = el.find_next("table")
            if tbl is not None:
                return tbl
    scope = soup.find(id="wikibody") or soup
    for text in heading_texts or []:
        for h in scope.find_all(tags):
            if text in h.get_text(" ", strip=True):
                tbl = h.find_next("table")
                if tbl is not None:
                    return tbl
    return None
