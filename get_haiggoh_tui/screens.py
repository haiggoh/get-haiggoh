"""get_haiggoh_tui.screens — MainScreen and the modal screens (Textual).

Task 7 of docs/superpowers/plans/2026-11-08-tui-01-get-haiggoh-tui.md.
The #info frame and the hover-following option list are PORTED from CSL
(free-agents/bin/session_picker.py:801 and :586 — comments name the source lines).
"""
from __future__ import annotations

import os
import subprocess
import time

from textual import on
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.message import Message
from textual.screen import ModalScreen, Screen
from textual.widgets import Button, Input, OptionList, Static
from textual.widgets.option_list import Option
from rich.text import Text

from . import cells
from .brew_gate import BUTTONS, INSTALL_ARGV, decline_lines, notice_text
from .menuspec import actions_with_back, build_argv, resolve_argv
from .routes import SELF_NAME
from .runstate import EMOJI, spinner_frames


# ---- pointing-hand pointer over clickables --------------------------------------------
# User 2026-11-30: "I often don't notice I can click a button with the mouse." Terminals that
# speak OSC 22 (Ghostty, kitty, foot, …) show a pointing hand when the app asks for one; Apple
# Terminal ignores the sequence silently (verified by hand 2026-11-30: no finger, no stray
# characters), so the cyan hover colour stays the cue there.
#
# Textual >= 7.4 does this natively (CSS `pointer`), but the pinned Textual 3.7.1 does not —
# so the App emits it itself. In 3.7.1 MouseMove, Enter and Leave all BUBBLE to the App, after
# the widget under the mouse has updated its own hover state, so one App-level handler sees
# every move. The hand appears only where a click really does something: a Button that is not
# disabled, or an OptionList row that is enabled and that the list itself calls clickable
# (`pointer_for_option`, e.g. a row with no menu is not a link). Leaving the clickables, the
# window, or the app (Unmount runs before the driver closes) restores the normal pointer, so a
# finger never sticks in the shell afterwards.

OSC22 = "\x1b]22;{}\x07"  # kitty pointer-shape protocol; BEL terminator as Textual 8 uses


def wants_pointer(widget) -> bool:
    """True when a click on `widget` (the widget under the mouse) would do something."""
    node = widget
    while node is not None:
        if getattr(node, "disabled", False):
            return False
        if isinstance(node, Button):
            return True
        if isinstance(node, OptionList):
            idx = node._mouse_hovering_over  # private in 3.7.1; pinned by tests/tui
            if idx is None or not 0 <= idx < node.option_count:
                return False
            option = node.get_option_at_index(idx)
            if option.disabled:
                return False
            check = getattr(node, "pointer_for_option", None)
            return True if check is None else bool(check(option))
        node = node.parent
    return False


class PointerShapeMixin:
    """Mix into the App (before `App` in the bases). Tracks the shape it last sent so the
    terminal gets one escape per change, never one per mouse move."""

    pointer_shape = "default"

    def sync_pointer(self) -> None:
        over = self.mouse_over
        self._send_pointer("pointer" if over is not None and wants_pointer(over) else "default")

    def _send_pointer(self, shape: str) -> None:
        if shape == self.pointer_shape:
            return
        self.pointer_shape = shape
        if self._driver is not None:
            self._driver.write(OSC22.format(shape))

    def on_mouse_move(self, event) -> None:
        self.sync_pointer()

    def on_enter(self, event) -> None:
        self.sync_pointer()

    def on_leave(self, event) -> None:
        self.sync_pointer()

    def on_unmount(self, event) -> None:
        self._send_pointer("default")


class HoverOptionList(OptionList):
    """OptionList that reports which row the mouse is over, so the info box follows the
    pointer as well as the keyboard highlight.
    PORTED from free-agents/bin/session_picker.py:586 (HoverOptionList)."""

    class Hovered(Message):
        def __init__(self, index: int | None):
            super().__init__()
            self.index = index

    # a row with no menu of its own is not a link: when highlighted or hovered it takes
    # this class instead of the cyan link look (user 2026-11-09)
    COMPONENT_CLASSES = OptionList.COMPONENT_CLASSES | {"option-list--option-nonlink"}

    def __init__(self, *a, **kw):
        super().__init__(*a, **kw)
        self.nonlink_ids: set[str] = set()

    def pointer_for_option(self, option) -> bool:
        """The finger only where a click acts: not on a row with no menu (nonlink), and not
        on the inert rows while a live run is going (B5: only quit still works)."""
        if option.id in self.nonlink_ids:
            return False
        return not (getattr(self.app, "run_active", False) and option.id != "action:quit")

    def _on_mouse_move(self, event):
        before = self._mouse_hovering_over
        super()._on_mouse_move(event)
        if self._mouse_hovering_over != before:
            self.post_message(self.Hovered(self._mouse_hovering_over))

    def render_line(self, y: int):
        try:
            index, offset = self._lines[self.scroll_offset.y + y]
            option = self.options[index]
        except IndexError:
            return super().render_line(y)
        active = self.highlighted == index or self._mouse_hovering_over == index
        if option.disabled or not active or option.id not in self.nonlink_ids:
            return super().render_line(y)
        style = self.get_visual_style("option-list--option", "option-list--option-nonlink")
        strips = self._get_option_render(option, style)
        return strips[offset] if offset < len(strips) else super().render_line(y)


def name_width(rows) -> int:
    """Column width for row names: the longest name + 2, floored at the historic 26 (user
    2026-12-01: a fixed 26 misaligned every longer name, and the 32-char
    claude-code-transcript-distiller then sat one space from its version — keep 3)."""
    return max(26, max((len(r.name) for r in rows), default=0) + 2)


def mark_width(rows) -> int:
    """Cells of the centred mark column (cells.mark_slot): 4 where 👨🏻‍💻 is 2 cells, 11 on
    Apple Terminal, which gives it 7 (user 2026-12-01: keep the mark, centre every picture)."""
    return cells.mark_slot(r.mark for r in rows)


def row_label(r, ticked: bool, mode: str | None = None, eligible: bool = True,
              deco: str | None = None, nw: int = 26, mw: int | None = None) -> Text:
    """A plain Text, never a markup string: as markup `[x]` parses as a style tag and is
    dropped, so ticked rows drew no box at all (user 2026-11-09). Browse mode (mode None)
    has no box; in a mode eligible rows get [x]/[ ] and the rest a blank of the same width.
    With `deco` (a live-run decoration) the body is f"{mark} {name:<{nw}} {deco}"; with `mw`
    the mark is centred in an mw-cell column (mark_width)."""
    status = {"current": "✓", "outdated": r.latest or "",
              "missing": "not installed", "unverified": "? unverified"}[r.status]
    installed = r.installed if r.installed else "—"
    mark = cells.mark_cell(r.mark, mw) if mw else cells.fit(r.mark)
    if deco is not None:
        body = f"{mark} {r.name:<{nw}} {deco}"
    else:
        body = f"{mark} {r.name:<{nw}} {installed:<8}  {status}"
    if mode is None:
        return Text(body)
    box = ("[x]" if ticked else "[ ]") if eligible else "   "
    return Text(f"{box} {body}")


# Menu rows lead in this order (user 2026-11-09); any other row with a menu follows in its
# incoming (marketplace) order. sorted() is stable, so unnamed rows keep that order.
LINK_ORDER = ("free-agents", "waypoints", "cost-tracker", "check-code")


def _link_rank(r) -> int:
    return LINK_ORDER.index(r.name) if r.name in LINK_ORDER else len(LINK_ORDER)


_MODE_TITLE = {None: "Install and keep every haiggoh plugin up to date",
               "update": "⬆️ Update — pick what to update",
               "install": "📥 Install — pick what to install",
               "uninstall": "🗑️ Uninstall — pick what to remove"}


class MainScreen(Screen):
    BINDINGS = [
        Binding("space", "tick", "tick", show=False),
        # arrows drive the list whatever has focus (a clicked button kept them before)
        Binding("down", "nav('down')", "down", show=False, priority=True),
        Binding("up", "nav('up')", "up", show=False, priority=True),
        Binding("escape", "back", "back", show=False),
        Binding("b", "back", "back", show=False),
        Binding("a", "all", "all", show=False),
        Binding("n", "none", "none", show=False),
        Binding("u", "update", "update", show=False),
        Binding("i", "install", "install", show=False),
        Binding("x", "uninstall", "uninstall", show=False),
        Binding("q", "quit", "quit", show=False),
    ]

    def compose(self):
        app = self.app
        yield Static("", id="title")  # rebuild_rows sets it: it follows the rows' mark column
        yield Static(_MODE_TITLE[None], id="subtitle")
        yield HoverOptionList(id="rows")
        # CSL order (session_picker.py:1043): spacer, then the info box right on the nav
        yield Static("", id="spacer")
        yield Static("", id="info")
        with Horizontal(id="buttons"):
            yield Button("Select all", id="btn-all")
            yield Button("Unselect all", id="btn-none")
            yield Button("Update 0", id="btn-update")
            yield Button("Install 0", id="btn-install")
            yield Button("Uninstall", id="btn-uninstall")
            yield Button("Abort", id="btn-abort")  # leaves a mode, runs nothing (user 2026-11-09)
        yield Static(app.summary, id="summary")
        yield Static(self._hint(), id="hint")

    def _hint(self):
        app = self.app
        if app.mode is None:
            keys = "↑↓ move · enter menu · u update · i install · x uninstall · q quit"
        else:
            keys = (f"space/enter tick · a all · n none · {app.mode[0]} or the button runs "
                    f"{app.mode} · esc or Abort back · q quit")
        return f"{keys} · get-haiggoh {app.version}"

    def on_screen_suspend(self):
        # user 2026-11-30: a popup (report etc.) owns the attention — dim the menu behind it
        self.set_class(True, "dimmed")

    def on_screen_resume(self):
        self.set_class(False, "dimmed")

    def on_mount(self):
        self._frame = 0
        self._frames = spinner_frames()
        self.set_interval(0.15, self._tick_run)  # B2: the repaint cadence IS the heartbeat
        self.apply_mode()
        self.rebuild_rows()
        self.app.refresh_buttons()
        self.query_one("#rows").focus()

    def _tick_run(self):
        """150 ms repaint while a run is live: spinner frame, bar, dim line, subtitle."""
        app = self.app
        if not app.run_active:
            return
        state = app.run_state
        self._frame += 1
        now = time.monotonic()
        ol = self.query_one("#rows", HoverOptionList)
        ids = [o.id for o in ol.options]
        width = ol.scrollable_content_region.width or 80
        if state is not None and state.current is not None and state.current.name in ids:
            r = next((r for r in app.rows if r.name == state.current.name), None)
            if r is not None:
                deco = state.row_decoration(r, self._frame, now, self._frames)
                ol.replace_option_prompt_at_index(
                    ids.index(state.current.name),
                    row_label(r, r.name in app.ticks, app.mode,
                              app.eligible(r) if app.mode else True, deco=deco,
                              nw=name_width(app.rows), mw=mark_width(app.rows)))
        if "runstatus" in ids:
            ol.replace_option_prompt_at_index(
                ids.index("runstatus"),
                Text(state.dim_line(self._frame, now, width, self._frames)))
        if state is not None:
            self.query_one("#subtitle", Static).update(state.subtitle(now))

    def apply_mode(self):
        app = self.app
        self.expanded = None  # a mode change collapses any open submenu
        self._expanded_payload = None
        self.query_one("#subtitle", Static).update(_MODE_TITLE[app.mode])
        self.query_one("#hint", Static).update(self._hint())
        for bid in ("#btn-all", "#btn-none", "#btn-abort"):
            self.query_one(bid).display = app.mode is not None

    def rebuild_rows(self):
        app = self.app
        # user 2026-12-01: the headline's mark sits in the rows' mark column — after the
        # 4-cell "[x] " box in a mode — so it lines up with get-haiggoh's own row
        box = "    " if app.mode else ""
        self.query_one("#title", Static).update(
            Text(f"{box}{cells.mark_cell('👨🏻‍💻', mark_width(app.rows))} Get Haiggoh"))
        ol = self.query_one("#rows", HoverOptionList)
        before = ol.highlighted
        keep = ol.options[before].id if before is not None and before < ol.option_count else None
        ol.clear_options()
        options = []
        sections: list[str] = []
        for r in app.rows:
            if r.section not in sections:
                sections.append(r.section)
        for section_index, section in enumerate(sections):
            title = "Claude Code plugins" if section == "plugin" else "Related tools"
            if section_index:  # two empty rows set each later group apart (user 2026-11-09)
                options += [Option("", id=f"gap:pre:{section}:{n}", disabled=True) for n in (1, 2)]
            options.append(Option(title, id=f"section:{section}", disabled=True))
            options.append(Option("", id=f"gap:head:{section}", disabled=True))  # user 2026-11-09
            rows = [r for r in app.rows if r.section == section]
            # items with an interactive menu first, a blank row, then the rest (user 2026-11-09)
            links = sorted((r for r in rows if r.menu), key=_link_rank)
            rest = [r for r in rows if not r.menu]
            for group_index, group in enumerate((links, rest)):
                if group_index == 1 and links and rest:
                    options.append(Option("", id=f"gap:{section}", disabled=True))
                for r in group:
                    eligible = app.eligible(r) if app.mode else True
                    deco = None
                    if app.run_state is not None:  # R3: a rebuild mid-run re-derives it
                        deco = app.run_state.row_decoration(
                            r, getattr(self, "_frame", 0), time.monotonic(),
                            getattr(self, "_frames", None) or spinner_frames())
                    options.append(Option(row_label(r, r.name in app.ticks, app.mode, eligible,
                                                    deco=deco, nw=name_width(app.rows),
                                                    mw=mark_width(app.rows)),
                                          id=r.name, disabled=not eligible))
                    if not app.run_active and self.expanded == r.name:
                        options.extend(self._sub_options(r))
        # actions after the repos, in their own group — CSL renders them "  Q) Quit"
        # (session_picker.py:1737); quit is one in every mode (user 2026-11-09)
        options.append(Option("", id="gap:actions", disabled=True))
        options.append(Option(Text("  Q) Quit"), id="action:quit"))
        if app.run_active and app.run_state is not None:
            # D5: one blank gap row, then the dim live-status line — only while running
            state = app.run_state
            width = ol.scrollable_content_region.width or 80
            frames = getattr(self, "_frames", None) or spinner_frames()
            options.append(Option("", id="gap:runstatus", disabled=True))
            options.append(Option(Text(state.dim_line(getattr(self, "_frame", 0),
                                                      time.monotonic(), width, frames)),
                                  id="runstatus", disabled=True))
        ol.nonlink_ids = set() if app.mode else {r.name for r in app.rows if not r.menu}
        ol.add_options(options)
        enabled = [i for i, o in enumerate(ol.options) if not o.disabled]
        if enabled:
            ids = [o.id for o in ol.options]
            ol.highlighted = ids.index(keep) if keep in ids and ids.index(keep) in enabled else enabled[0]

    def _row_at(self, index):
        if index is None:
            return None
        ol = self.query_one("#rows", HoverOptionList)
        if index < 0 or index >= ol.option_count:
            return None
        oid = ol.get_option_at_index(index).id
        if not oid:
            return None
        if str(oid).startswith("sub:"):  # a sub-option shows its parent row's info
            oid = str(oid)[4:].rsplit(":", 1)[0]
        if str(oid).startswith("section:"):
            return None
        return next((r for r in self.app.rows if r.name == oid), None)

    def on_option_list_option_highlighted(self, event):
        # info box follows the KEYBOARD highlight (CSL pattern, session_picker.py:586)
        if event.option_list.id != "rows":
            return
        row = self._row_at(event.option_index)
        if row:
            self.app.show_info_for(row.name)

    def on_hover_option_list_hovered(self, event):
        # …and the MOUSE hover (HoverOptionList.Hovered posted on mouse move)
        row = self._row_at(event.index)
        if row:
            self.app.show_info_for(row.name)

    def on_option_list_option_selected(self, event):
        # the focused OptionList owns the enter key (its "select" binding), so "open"
        # arrives here as OptionSelected on #rows
        if event.option_list.id != "rows":
            return
        if self.app.run_active and event.option.id != "action:quit":
            return  # B5: enter-to-run / open is inert while a run is live
        if event.option.id == "action:quit":
            self.action_quit()
            return
        oid = str(event.option.id or "")
        if oid.startswith("sub:"):
            self._run_sub(oid)  # during a run there are no sub options (rebuild_rows skips them)
            return
        if self.app.mode:
            # user 2026-12-01: in a mode, selecting a row (click or enter) TICKS it —
            # the run goes through the mode key again or the mode button
            self._tick_row(self._row_at(event.option_index))
            return
        self.action_open()

    def action_nav(self, direction: str):
        ol = self.query_one("#rows", HoverOptionList)
        if direction == "down":
            ol.action_cursor_down()
        else:
            ol.action_cursor_up()

    def action_back(self):
        if self.app.run_active:
            self.app.on_run_escape()  # Esc during a run opens the cancel flow
            return
        if not self.app.mode and self.expanded:
            self._collapse()  # Esc closes the open submenu first (browse mode)
            return
        if self.app.mode:
            self.app.leave_mode()

    def _run_mode(self):
        app = self.app
        if app.run_active:
            return  # B5: no second run while one is live
        mode = app.mode
        if not any(r.name in app.ticks and app.eligible(r) for r in app.rows):
            app.notify(f"Nothing ticked to {mode}.", severity="warning")
            return
        if mode == "uninstall":
            if app.ticks == {SELF_NAME}:
                app.push_screen(SelfUninstallWarning())
            else:
                app.push_screen(ConfirmScreen())
            return
        app.run_op(mode)

    def _mode_key(self, mode: str):
        if self.app.run_active:
            return  # B5: mode keys are inert during a run
        # first press enters the mode; the same key again runs it (user 2026-11-09)
        if self.app.mode == mode:
            self._run_mode()
        else:
            self.app.enter_mode(mode)

    def action_tick(self):
        if self.app.run_active or not self.app.mode:
            return  # B5 / browse mode has no checkboxes
        self._tick_row(self._row_at(self.query_one("#rows", HoverOptionList).highlighted))

    def _tick_row(self, row):
        if not row or not self.app.eligible(row):
            return
        if row.name in self.app.ticks:
            self.app.ticks.discard(row.name)
        else:
            self.app.ticks.add(row.name)
        self.rebuild_rows()
        self.app.refresh_buttons()

    def action_all(self):
        if self.app.run_active or not self.app.mode:
            return
        self.app.ticks = {r.name for r in self.app.rows if self.app.eligible(r)}
        self.rebuild_rows()
        self.app.refresh_buttons()

    def action_none(self):
        if self.app.run_active or not self.app.mode:
            return
        self.app.ticks = set()
        self.rebuild_rows()
        self.app.refresh_buttons()

    def action_update(self):
        self._mode_key("update")

    def action_install(self):
        self._mode_key("install")

    def action_uninstall(self):
        self._mode_key("uninstall")

    expanded: str | None = None
    _expanded_payload: tuple | None = None  # (row name, menu kind, payload) at expansion time

    def action_open(self):
        # user 2026-11-30: enter on a link row EXPANDS its accordion submenu (install /
        # update / launch / new terminal) instead of opening the menu directly
        app = self.app
        if app.run_active:
            return  # B5: no expansion while a run is live
        row = self._row_at(self.query_one("#rows", HoverOptionList).highlighted)
        if not row or not row.menu:
            return  # not a link: enter does nothing (its hover look already says so)
        if self.expanded == row.name:
            self._collapse()
            return
        kind, payload = app.menu_for(row)  # probed once per expansion, never per repaint
        if not self._sub_keys(row, kind):
            if self.expanded:
                self._collapse()  # a dead row closes the previous accordion too
            if kind == "missing":
                app.notify(str(payload), severity="warning")
            return  # nothing actionable to offer (e.g. dead command on a current row)
        self.expanded = row.name
        self._expanded_payload = (row.name, kind, payload)
        self.rebuild_rows()

    def _collapse(self):
        ol = self.query_one("#rows", HoverOptionList)
        if self.expanded:
            ids = [o.id for o in ol.options]
            if self.expanded in ids:
                ol.highlighted = ids.index(self.expanded)  # land back on the parent row
        self.expanded = None
        self._expanded_payload = None
        self.rebuild_rows()

    @staticmethod
    def _sub_keys(r, kind):
        keys = []
        if r.status == "missing":
            keys.append(("install", "install"))
        elif r.status == "outdated":
            keys.append(("update", "update"))
        if kind in ("spec", "app", "legacy"):
            keys.append(("launch", "launch in this window"))
        if kind in ("spec", "legacy", "app"):
            # user 2026-12-01: app rows (human-shell, iphone-cloudsync) get it too —
            # it runs `open -a <App>` inside the new Terminal window
            keys.append(("newterm", "start in a new terminal"))
        return keys

    def _sub_options(self, r):
        _name, kind, _payload = self._expanded_payload or (None, None, None)
        return [Option(Text(f"   ▸ {label}"), id=f"sub:{r.name}:{key}")
                for key, label in self._sub_keys(r, kind)]

    def _run_sub(self, oid: str):
        app = self.app
        # rsplit: a row name may itself contain ':' — only the LAST colon separates the key
        name, key = oid[4:].rsplit(":", 1)
        row = next((r for r in app.rows if r.name == name), None)
        if row is None:
            return
        kind, payload = (self._expanded_payload or (None, None, None))[1:]
        self._collapse()
        if key in ("install", "update"):
            app.ticks = {name}
            app.run_op(key)
            return
        if key == "launch":
            self._launch(row, kind, payload)
        elif key == "newterm":
            if kind == "app":
                argv = ["/usr/bin/open", "-a", str(row.menu.get("app") or row.name)]
            else:
                argv = resolve_argv(row, list(row.menu.get("argv") or []))
            if argv is None:
                raw = (row.menu.get("argv") or [""])[0]
                app.notify(f"{row.name}: can't find {raw} on PATH or in the installed plugin",
                           severity="warning")
                return
            try:
                app.term_opener(argv)
            except OSError as exc:
                app.notify(f"Couldn't open a new terminal for {row.name}: {exc.strerror or exc}",
                           severity="error")
            except subprocess.CalledProcessError as exc:
                app.notify(f"Couldn't open a new terminal for {row.name}: osascript exited {exc.returncode}",
                           severity="error")

    def _launch(self, row, kind, payload):
        """The old direct-open behaviour, now reached via the 'launch' sub-option."""
        app = self.app
        if kind == "spec":
            app.push_screen(ItemMenuScreen(row, payload))
        elif kind == "app":
            try:
                app.app_opener(list(payload))
                app.notify(f"Opening {os.path.basename(payload[-1])[:-4]}…")
            except OSError as exc:
                app.notify(f"Couldn't open {payload[-1]}: {exc.strerror or exc}", severity="error")
        elif kind == "legacy":
            failed = None
            with app.suspend_fn():
                try:
                    if app.legacy_runner is not None:
                        app.legacy_runner(list(payload))
                    else:
                        subprocess.run(list(payload), check=False)
                except OSError as exc:  # never a traceback that kills the TUI
                    failed = f"Couldn't open {payload[0]}: {exc.strerror or exc}"
            if failed:
                app.notify(failed, severity="error")
            ol = self.query_one("#rows", HoverOptionList)
            ids = [o.id for o in ol.options]
            if row.name in ids:
                ol.highlighted = ids.index(row.name)  # return to the same highlighted row

    def action_quit(self):
        if self.app.run_active:
            self.app.notify("Run in progress — esc to cancel")  # B5: never orphan a run
            return
        self.app.exit()

    @on(Button.Pressed, "#btn-all")
    def _b_all(self):
        if self.app.run_active:
            return
        self.action_all()

    @on(Button.Pressed, "#btn-none")
    def _b_none(self):
        if self.app.run_active:
            return
        self.action_none()

    @on(Button.Pressed, "#btn-update")
    def _b_update(self):
        if self.app.run_active:
            return
        self.action_update()

    @on(Button.Pressed, "#btn-install")
    def _b_install(self):
        if self.app.run_active:
            return
        self.action_install()

    @on(Button.Pressed, "#btn-abort")
    def _b_abort(self):
        if self.app.run_active:
            return
        self.action_back()

    @on(Button.Pressed, "#btn-uninstall")
    def _b_uninstall(self):
        if self.app.run_active:
            return
        self.action_uninstall()


class ConfirmScreen(ModalScreen):
    """Uninstall confirm: lists every ticked installed item and what removing it takes away."""

    BINDINGS = [Binding("enter", "confirm", "confirm", show=False),
                Binding("escape", "dismiss", "cancel", show=False)]

    def __init__(self):
        super().__init__()
        app = self.app
        lines = ["Uninstall these? You can reinstall them from the haiggoh marketplace.", ""]
        for r in app.rows:
            if r.name in app.ticks and r.status in ("current", "outdated", "unverified"):
                lines.append(f"{r.mark} {r.name} — Adds: {r.adds}")
        self.confirm_text = "\n".join(lines)

    def compose(self):
        yield Static(self.confirm_text, id="confirm-text")
        with Horizontal(id="buttons"):
            yield Button("Uninstall", id="btn-confirm")
            yield Button("Cancel", id="btn-cancel")

    def action_confirm(self):
        self.dismiss()
        self.app.run_op("uninstall")

    def action_dismiss(self):
        self.dismiss()

    @on(Button.Pressed, "#btn-confirm")
    def _c(self):
        self.action_confirm()

    @on(Button.Pressed, "#btn-cancel")
    def _x(self):
        self.dismiss()


class SelfUninstallWarning(ModalScreen):
    warning_text = ("Uninstalling Get Haiggoh removes this manager — you can reinstall it "
                    "from the haiggoh marketplace.")

    BINDINGS = [Binding("enter", "confirm", "confirm", show=False),
                Binding("escape", "dismiss", "cancel", show=False)]

    def compose(self):
        yield Static(self.warning_text, id="warning")
        with Horizontal(id="buttons"):
            yield Button("Uninstall anyway", id="btn-confirm")
            yield Button("Cancel", id="btn-cancel")

    def action_confirm(self):
        self.dismiss()
        self.app.ticks = {SELF_NAME}
        self.app.run_op("uninstall")

    def action_dismiss(self):
        self.dismiss()

    @on(Button.Pressed, "#btn-confirm")
    def _c(self):
        self.action_confirm()

    @on(Button.Pressed, "#btn-cancel")
    def _x(self):
        self.dismiss()


class BrewNoticeScreen(ModalScreen):
    """The 🍺 Homebrew moment: honest notice, two buttons. The installer ALWAYS runs
    under App.suspend() (it needs the real terminal for the password) and
    verify_installed() decides what happens next — never assumed."""

    BINDINGS = [Binding("enter", "install_brew", "install", show=False),
                Binding("c", "decline", "continue without", show=False)]

    def __init__(self, names):
        super().__init__()
        self.names = list(names)
        self.notice = notice_text(self.names)

    def compose(self):
        yield Static(self.notice, id="notice")
        with Horizontal(id="buttons"):
            yield Button(BUTTONS[0], id="btn-install-brew")
            yield Button(BUTTONS[1], id="btn-continue")

    def action_install_brew(self):
        app = self.app
        with app.suspend_fn():
            if app.installer_runner is not None:
                app.installer_runner(INSTALL_ARGV)
            else:
                subprocess.run(INSTALL_ARGV, check=False)
        if app.verify_installed():
            app.brew_present = True
            self.dismiss()
            app.run_op(app._pending_op)
        else:
            # the installer ran but brew still does not resolve: decline path, not success
            app.decline_lines = decline_lines(app.rows, self.names)
            app._brew_declined = True
            self.dismiss()

    def action_decline(self):
        app = self.app
        app.brew_allowed = False
        app._brew_declined = True
        app.decline_lines = decline_lines(app.rows, self.names)
        self.dismiss()
        app.run_op(app._pending_op)

    @on(Button.Pressed, "#btn-install-brew")
    def _i(self):
        self.action_install_brew()

    @on(Button.Pressed, "#btn-continue")
    def _c(self):
        self.action_decline()


class CancelConfirmScreen(ModalScreen):
    """"Cancel the run? y/n" — Yes leads to the mode dialog, No dismisses and the run
    continues. escape routes through app.on_run_escape() so a quick second Esc is the
    immediate-cancel shortcut; a single later Esc just dismisses this dialog."""

    BINDINGS = [Binding("y", "yes", show=False),
                Binding("n", "no", show=False),
                Binding("escape", "esc", show=False)]

    def compose(self):
        yield Static("Cancel the run? y/n", id="cancel-q")
        with Horizontal(id="buttons"):
            yield Button("Yes", id="btn-yes")
            yield Button("No", id="btn-no")

    def action_yes(self):
        self.dismiss()
        self.app.push_screen(CancelModeScreen())

    def action_no(self):
        self.dismiss()

    def action_esc(self):
        self.app.on_run_escape()

    @on(Button.Pressed, "#btn-yes")
    def _y(self):
        self.action_yes()

    @on(Button.Pressed, "#btn-no")
    def _n(self):
        self.action_no()


class CancelModeScreen(ModalScreen):
    """How to stop: finish the current item, then stop — or cancel immediately (B7
    names the risk of the immediate path). escape dismisses with no cancel."""

    WARNING = ("Stopping immediately kills the running command — it can leave a plugin "
               "half-updated or a Homebrew lock behind.")

    BINDINGS = [Binding("f", "finish", show=False),
                Binding("c", "immediate", show=False),
                Binding("escape", "esc", show=False)]

    def compose(self):
        yield Static("How should the run stop?", id="cancel-mode-q")
        yield Static(self.WARNING, id="cancel-warning")
        with Horizontal(id="buttons"):
            yield Button("Finish current item, then stop", id="btn-finish")
            yield Button("Cancel and stop immediately", id="btn-immediate")

    def action_finish(self):
        self.app.cancel_run("after_current")
        self.dismiss()

    def action_immediate(self):
        self.app.cancel_run("immediate")
        self.dismiss()

    def action_esc(self):
        self.dismiss()

    @on(Button.Pressed, "#btn-finish")
    def _f(self):
        self.action_finish()

    @on(Button.Pressed, "#btn-immediate")
    def _c(self):
        self.action_immediate()


class RunReportScreen(ModalScreen):
    """Closing report of a bulk run: one line per result — ✓ name (route), or
    ✗ name — route: <first non-empty output line[:100]> / timed out / cancelled,
    – name — skipped. enter / escape / Done dismiss."""

    BINDINGS = [Binding("enter", "dismiss", "done", show=False),
                Binding("escape", "dismiss", "done", show=False)]

    def __init__(self, op, results, error: str | None = None):
        super().__init__()
        self.op = op
        self.results = list(results)
        self.error = error
        self._dismissed = False

    def compose(self):
        k = sum(1 for r in self.results if r.ok)
        m = len(self.results) - k  # failed = every non-ok, skipped included
        # a small centered BOX, not a full screen: the screen stays transparent so the
        # live menu remains visible behind the report (dogfood feedback 2026-11-25)
        with Vertical(id="report-box"):
            yield Static(f"{EMOJI[self.op]} {self.op.capitalize()} report — {k} ok · {m} failed",
                         id="report-title")
            yield Static(Text(self._body()), id="report-text")  # Text, never a markup string (0.10.2 bug)
            with Horizontal(id="buttons"):
                done = Button("Done", id="btn-done")
                # Textual's Button has line-pad 1, and its CSS parser refuses 0 for integer
                # properties (3.7.1 _process_integer) — set here so Done shares the box's edge
                done.styles.line_pad = 0
                yield done

    def _body(self):
        lines = [self.error] if self.error else []
        for res in self.results:
            if res.ok:
                lines.append(f"✓ {res.step.name} ({res.step.route})")
            elif res.outcome == "timed_out":
                lines.append(f"✗ {res.step.name} — timed out")
            elif res.outcome == "cancelled":
                lines.append(f"✗ {res.step.name} — cancelled")
            elif res.outcome == "skipped":
                lines.append(f"– {res.step.name} — skipped")
            else:
                first = next((ln for ln in res.output.splitlines() if ln.strip()), "")
                lines.append(f"✗ {res.step.name} — {res.step.route}: {first[:100]}")
        return "\n".join(lines)

    def action_dismiss(self):
        if self._dismissed:
            return  # a binding (enter/escape) and on_key can both see one keypress
        self._dismissed = True
        self.dismiss()

    def on_key(self, event) -> None:
        # user 2026-11-30: any key confirms the report — Done/enter/escape already do.
        # stop() keeps the key from leaking to the screen below's bindings after the pop
        # (measured: without it, "x" dismissed the report AND entered uninstall mode)
        event.stop()
        self.action_dismiss()

    @on(Button.Pressed, "#btn-done")
    def _d(self):
        self.dismiss()


class ItemMenuScreen(ModalScreen):
    """A menu-spec overlay: renders the item's declared actions (Back LAST), asks each
    prompt as a dialog, builds argv from the answers (never shell-joined), shows panel
    output in a panel or hands the terminal over for output: terminal."""

    BINDINGS = [Binding("escape", "dismiss", "back", show=False)]

    def __init__(self, row, spec):
        super().__init__()
        self.row = row
        self.spec = spec
        self.actions = actions_with_back(spec)

    def compose(self):
        yield Static(cells.fit(self.spec.get("title", self.row.name)), id="menu-title")
        yield OptionList(id="menu-actions")
        yield Static("", id="menu-out")

    def on_mount(self):
        ol = self.query_one("#menu-actions", OptionList)
        ol.add_options([Option(cells.fit(a.get("label", "?")), id=f"act:{i}")
                        for i, a in enumerate(self.actions)])

    def on_option_list_option_selected(self, event):
        if event.option_list.id != "menu-actions":
            return
        i = int(str(event.option.id).split(":", 1)[1])
        action = self.actions[i]
        if action.get("label") == "👨🏻‍💻 Back to Get Haiggoh":
            self.dismiss()
            return
        answers = {}
        prompts = action.get("prompts") or []
        if prompts:
            self.app.push_screen(PromptDialog(action, prompts, answers, on_done=self._run_action))
        else:
            self._run_action(action, answers)

    def _run_action(self, action, answers):
        argv = build_argv(action, answers)
        if action.get("output") == "terminal":
            with self.app.suspend_fn():
                subprocess.run(argv, check=False)
            return
        r = subprocess.run(argv, capture_output=True, text=True)
        self.query_one("#menu-out", Static).update((r.stdout or "") + (r.stderr or ""))


class PromptDialog(ModalScreen):
    def __init__(self, action, prompts, answers, on_done):
        super().__init__()
        self.action = action
        self.prompts = list(prompts)
        self.answers = answers
        self.on_done = on_done

    def compose(self):
        p = self.prompts[0]
        yield Static(p.get("question", ""), id="q")
        if p.get("type") == "choice":
            yield OptionList(id="choices")
        else:
            yield Input(value=p.get("default") or "", id="answer")
        yield Button("OK", id="btn-ok")

    def on_mount(self):
        p = self.prompts[0]
        if p.get("type") == "choice":
            ol = self.query_one("#choices", OptionList)
            ol.add_options([Option(c.get("label", c.get("value", "?")), id=c.get("value", "?"))
                            for c in (p.get("choices") or [])])

    def _submit(self):
        p = self.prompts[0]
        if p.get("type") == "choice":
            ol = self.query_one("#choices", OptionList)
            idx = ol.highlighted
            choice = (p.get("choices") or [])[idx]
            self.answers[p["id"]] = choice.get("value", "")
        else:
            self.answers[p["id"]] = self.query_one("#answer", Input).value
        rest = self.prompts[1:]
        if rest:
            self.app.push_screen(PromptDialog(self.action, rest, self.answers, self.on_done))
            self.dismiss()
        else:
            self.dismiss()
            self.on_done(self.action, self.answers)

    @on(Button.Pressed, "#btn-ok")
    def _ok(self):
        self._submit()

    @on(Input.Submitted, "#answer")
    def _sub(self):
        self._submit()


class ResumeScreen(ModalScreen):
    """A leftover pending file from a crash is offered for resume — never silently replayed."""

    BINDINGS = [Binding("r", "resume", "resume", show=False),
                Binding("d", "discard", "discard", show=False)]

    def __init__(self, pending):
        super().__init__()
        self.pending = pending

    def compose(self):
        yield Static("A previous bulk run was interrupted. Resume it?", id="resume-q")
        with Horizontal(id="buttons"):
            yield Button("Resume", id="btn-resume")
            yield Button("Discard", id="btn-discard")

    def action_resume(self):
        from .runner import consume_pending
        data = consume_pending(self.app.pending_path) or self.pending
        self.dismiss()
        self.app.ticks = set(data.get("names") or [])
        self.app.run_op(data.get("op", "update"))

    def action_discard(self):
        from .runner import clear_pending
        clear_pending(self.app.pending_path)
        self.dismiss()

    @on(Button.Pressed, "#btn-resume")
    def _r(self):
        self.action_resume()

    @on(Button.Pressed, "#btn-discard")
    def _d(self):
        self.action_discard()
