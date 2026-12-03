"""Conservative parsing of the two locally configured Codex usage meters."""

import re
import unicodedata

_LABELS = {
    "five_hour": re.compile(
        r"\b(?:5\s*(?:[-‐‑–]\s*)?(?:h(?:ours?)?|ти\s*[-‐‑–]?\s*часов\w*|часов\w*|ч\.?)|"
        r"five[-‐‑– ]hour)\b"
    ),
    "weekly": re.compile(r"\b(?:weekly|недель\w*|за\s+неделю)\b"),
}
# Do not read "5" out of "95.5%", "1095%", "-5%" or "98%%".
_PERCENT = re.compile(r"(?<![\w.,+\-])(100|[1-9]?[0-9])\s*%(?![\w%])")
_ANY_PERCENT = re.compile(r"[0-9]+(?:[.,][0-9]+)?\s*%")
_REMAINING = re.compile(r"\b(?:remaining|left|остал\w*|доступн\w*)\b")
_USED = re.compile(r"\b(?:used|consumed|использован\w*|израсходован\w*|потрачен\w*)\b")


def remaining_percent(text: str, window: str, bare: str = "") -> int | None:
    """Read an unambiguous integer percentage for the named window or abstain."""
    text = unicodedata.normalize("NFKC", text).casefold().replace("−", "-")
    other = "weekly" if window == "five_hour" else "five_hour"
    if not _LABELS[window].search(text) or _LABELS[other].search(text):
        return None

    matches = list(_PERCENT.finditer(text))
    if len(matches) != 1 or len(_ANY_PERCENT.findall(text)) != 1 or text.count("%") != 1:
        return None
    match = matches[0]
    # Check qualifiers on the percentage line, not in unrelated reset text.
    start = text.rfind("\n", 0, match.start()) + 1
    end = text.find("\n", match.end())
    line = text[start : len(text) if end < 0 else end]
    # Reject a sign separated from its number by spaces.
    if re.search(r"[+-]\s*$", text[start:match.start()]):
        return None
    left, used = bool(_REMAINING.search(line)), bool(_USED.search(line))
    value = int(match.group(1))
    if left and used:
        return None
    if left or (not used and bare == "remaining"):
        return value
    if used or bare == "used":
        return 100 - value
    return None
