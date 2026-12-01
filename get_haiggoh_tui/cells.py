"""get_haiggoh_tui.cells — keep Textual's cell widths and Apple Terminal's in agreement.

Rich (Textual's layout) measures emoji grapheme-aware: ⚖️ and 👨🏻‍💻 are 2 cells each, as
Ghostty and iTerm2 draw them. Apple Terminal moves its cursor by its own per-codepoint table
(measured 2026-12-01 with CPR in Terminal.app; tests/tui/test_cells_align.py pins it):
U+FE0F 0, U+200D 1, a skin-tone modifier 2, any other codepoint as Rich counts it alone —
so ⚖️ advances 1 and 👨🏻‍💻 advances 7. Every disagreement shifts the rest of that screen
line, including the borders of a popup composited onto it (user 2026-12-01).

One fix per direction, both only on Apple Terminal:
- the terminal advances LESS (VS16 on a narrow base): the driver sends one space after it
  (to_apple_terminal) — the emoji is painted 2 wide over that cell, verified by eye;
- the terminal advances MORE (ZWJ / skin-tone sequences): fit() reserves the extra cells with
  PAD before layout and the driver drops PAD on the way out. The picture is painted in the
  run's first 2 cells and nothing may be written into the rest (it breaks the picture).
"""
from __future__ import annotations

import os
import re

from rich.cells import cell_len

PAD = ""  # private-use placeholder: one cell to Rich, never sent to the terminal
_TONES = range(0x1F3FB, 0x1F400)
_EMOJI = r"[\U0001F000-\U0001FAFF☀-➿]"
# an emoji sequence Apple Terminal may over-advance: modifiers and ZWJ-joined parts
_SEQ = re.compile(rf"{_EMOJI}[️\U0001F3FB-\U0001F3FF]?(?:‍{_EMOJI}[️\U0001F3FB-\U0001F3FF]?)*")
# VS16 that ends a cluster (not a keycap, not mid-ZWJ-sequence)
_VS16 = re.compile(r"(.)️(?![⃣‍])")


def apple_terminal() -> bool:
    return os.environ.get("TERM_PROGRAM", "") == "Apple_Terminal"


def at_advance(text: str) -> int:
    """Cells Apple Terminal's cursor moves for `text` (plain text, the measured rules)."""
    n = 0
    for ch in text:
        cp = ord(ch)
        n += 0 if cp == 0xFE0F else 1 if cp == 0x200D else 2 if cp in _TONES else cell_len(ch)
    return n


def fit(text: str) -> str:
    """On Apple Terminal, reserve the extra cells it advances for ZWJ / skin-tone sequences,
    so Textual lays the rest of the line out where the terminal really draws it."""
    if not apple_terminal():
        return text

    def pad(m):
        extra = at_advance(m.group()) - cell_len(m.group())
        return m.group() + PAD * extra if extra > 0 else m.group()
    return _SEQ.sub(pad, text)


def to_apple_terminal(data: str) -> str:
    """The driver half: drop PAD, and send the second cell Textual counted for a VS16 emoji
    on a narrow base (Apple Terminal paints it 2 wide but advances only 1)."""
    data = data.replace(PAD, "")
    return _VS16.sub(lambda m: m.group() + " " if cell_len(m.group(1)) == 1 else m.group(), data)


def mark_slot(marks) -> int:
    """Width of the centred mark column: the narrowest one that centres every picture (its
    Rich width) while its whole advance still fits after the left pad (user 2026-12-01)."""
    sizes = [(cell_len(m), cell_len(fit(m))) for m in marks]
    width = max((adv for _, adv in sizes), default=2)
    while any((width - vis) // 2 + adv > width for vis, adv in sizes):
        width += 1
    return width


def mark_cell(mark: str, width: int) -> str:
    """`mark` centred in a `width`-cell column; an odd spare cell goes to the right."""
    fitted = fit(mark)
    left = (width - cell_len(mark)) // 2
    return " " * left + fitted + " " * (width - left - cell_len(fitted))
