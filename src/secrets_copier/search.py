"""Interactive fuzzy search using prompt_toolkit."""
from __future__ import annotations

from prompt_toolkit import Application
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import Layout
from prompt_toolkit.layout.containers import HSplit, Window
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
from prompt_toolkit.styles import Style

from .store import search_entries

STYLE = Style.from_dict({
    "title":    "bold cyan",
    "selected": "reverse bold",
    "item":     "",
    "type":     "ansigreen",
    "hint":     "ansigray italic",
})

TYPE_COLORS = {
    "password": "ansired",
    "url":      "ansiblue",
    "note":     "ansiyellow",
}

MAX_RESULTS = 5


def run_search(key: bytes, initial_type: str | None = None) -> dict | None:
    """
    Launch interactive search. Returns the selected entry dict or None.
    The user can prefix the query with `password:`, `url:`, or `note:` to filter.
    """
    results: list[dict] = []
    selected_idx: int = 0
    chosen: dict | None = None

    search_buffer = Buffer(name="search")

    def get_results_text():
        nonlocal results, selected_idx
        lines = []
        if not results:
            lines.append(("class:hint", "  No results\n"))
        for i, entry in enumerate(results):
            t_color = TYPE_COLORS.get(entry["type"], "")
            prefix = "▶ " if i == selected_idx else "  "
            cls = "class:selected" if i == selected_idx else "class:item"
            lines.append((cls, f"{prefix}"))
            lines.append((f"class:type {t_color}", f"[{entry['type']:<8}]"))
            lines.append((cls, f"  {entry['name']}\n"))
        return lines

    def get_header_text():
        return [
            ("class:title", "  secrets-copier  "),
            ("class:hint", "  ↑/↓ navigate  Enter select  Esc cancel\n"),
            ("class:hint", "  type filter: password: | url: | note:\n"),
        ]

    def _refresh(_=None):
        nonlocal results, selected_idx
        text = search_buffer.text
        # Parse optional type prefix
        filter_type = initial_type
        query = text
        for prefix in ("password:", "url:", "note:"):
            if text.startswith(prefix):
                filter_type = prefix.rstrip(":")
                query = text[len(prefix):]
                break
        results = search_entries(key, query, entry_type=filter_type, limit=MAX_RESULTS)
        selected_idx = min(selected_idx, max(0, len(results) - 1))
        results_control.text = get_results_text  # type: ignore[assignment]
        app.invalidate()

    search_buffer.on_text_changed += _refresh  # type: ignore[operator]

    kb = KeyBindings()

    @kb.add("up")
    def _up(_):
        nonlocal selected_idx
        if selected_idx > 0:
            selected_idx -= 1
        app.invalidate()

    @kb.add("down")
    def _down(_):
        nonlocal selected_idx
        if selected_idx < len(results) - 1:
            selected_idx += 1
        app.invalidate()

    @kb.add("enter")
    def _enter(_):
        nonlocal chosen
        if results:
            chosen = results[selected_idx]
        app.exit()

    @kb.add("escape")
    @kb.add("c-c")
    def _cancel(_):
        app.exit()

    results_control = FormattedTextControl(text=get_results_text)

    layout = Layout(
        HSplit([
            Window(content=FormattedTextControl(get_header_text), height=2),
            Window(height=1, content=BufferControl(buffer=search_buffer),
                   left_margins=[],
                   style="class:input"),
            Window(content=results_control, height=MAX_RESULTS + 1),
        ])
    )

    app = Application(
        layout=layout,
        key_bindings=kb,
        style=STYLE,
        full_screen=False,
        mouse_support=False,
    )

    # Seed initial results
    _refresh()
    app.run()
    return chosen
