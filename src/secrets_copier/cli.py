"""CLI entrypoint for secrets-copier."""
from __future__ import annotations

from typing import Annotated, Optional

import click
import typer
from rich.console import Console
from rich.table import Table

from . import clipboard, session, store

app = typer.Typer(
    name="secrets",
    help="Local encrypted secrets manager.",
    add_completion=False,
    no_args_is_help=True,
)
console = Console()
err_console = Console(stderr=True)

VALID_TYPES = ("password", "url", "note")


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _unlock() -> bytes:
    """Return the vault key, prompting for master password if needed."""
    key = session.load_session()
    if key:
        return key

    if not store.vault_exists():
        console.print("[bold yellow]No vault found. Creating a new vault.[/bold yellow]")
        password = typer.prompt("Set master password", hide_input=True, confirmation_prompt=True)
        key = store.derive_key(password)
        store.init_vault(key)
        session.save_session(key)
        console.print("[green]Vault created.[/green]")
        return key

    password = typer.prompt("Master password", hide_input=True)
    key = store.derive_key(password)
    try:
        store.list_entries(key)  # Validate key
    except ValueError as exc:
        err_console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1)
    session.save_session(key)
    return key


def _type_arg(value: str) -> str:
    if value not in VALID_TYPES:
        err_console.print(f"[red]Type must be one of: {', '.join(VALID_TYPES)}[/red]")
        raise typer.Exit(1)
    return value


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@app.command()
def add(
    entry_type: Annotated[str, typer.Argument(help="Type: password | url | note")],
    name: Annotated[str, typer.Argument(help="Unique name for the entry")],
    value: Annotated[Optional[str], typer.Argument(help="Value to store")] = None,
    notes: Annotated[str, typer.Option("--notes", "-n", help="Optional notes")] = "",
) -> None:
    """Add a new entry to the vault."""
    _type_arg(entry_type)
    key = _unlock()

    if value is None:
        if entry_type == "note":
            value = click.edit("")
            if not value or not value.strip():
                err_console.print("[red]Aborted: empty note.[/red]")
                raise typer.Exit(1)
            value = value.strip()
        else:
            hide = entry_type == "password"
            value = typer.prompt(
                f"Enter {entry_type} value",
                hide_input=hide,
                confirmation_prompt=hide,
            )

    store.add_entry(key, name, entry_type, value, notes)
    console.print(f"[green]Added[/green] [{entry_type}] [bold]{name}[/bold]")


@app.command()
def update(
    entry_type: Annotated[str, typer.Argument(help="Type: password | url | note")],
    name: Annotated[str, typer.Argument(help="Entry name")],
    value: Annotated[Optional[str], typer.Argument(help="New value (optional)")] = None,
    notes: Annotated[Optional[str], typer.Option("--notes", "-n", help="Replace notes")] = None,
) -> None:
    """Update an entry. Passwords are replaced; urls/notes open in an editor."""
    _type_arg(entry_type)
    key = _unlock()

    entry = store.get_entry(key, name, entry_type)
    if not entry:
        err_console.print(f"[red]Not found:[/red] [{entry_type}] {name}")
        raise typer.Exit(1)

    if value is None:
        if entry_type == "password":
            # Passwords are always replaced via a hidden prompt.
            value = typer.prompt(
                "Enter new password value",
                hide_input=True,
                confirmation_prompt=True,
            )
        else:
            # url / note: edit the existing value in an editor.
            edited = click.edit(entry["value"])
            if edited is None:
                err_console.print("[red]Aborted: no changes.[/red]")
                raise typer.Exit(1)
            value = edited.strip()
            if not value:
                err_console.print("[red]Aborted: empty value.[/red]")
                raise typer.Exit(1)

    store.update_entry(key, name, value=value, notes=notes, entry_type=entry_type)
    console.print(f"[green]Updated[/green] [{entry_type}] [bold]{name}[/bold]")


@app.command()
def get(
    entry_type: Annotated[str, typer.Argument(help="Type: password | url | note")],
    name: Annotated[str, typer.Argument(help="Entry name")],
) -> None:
    """Retrieve an entry. Passwords are copied to clipboard; others are printed."""
    _type_arg(entry_type)
    key = _unlock()

    entry = store.get_entry(key, name, entry_type)
    if not entry:
        err_console.print(f"[red]Not found:[/red] [{entry_type}] {name}")
        raise typer.Exit(1)

    if entry["type"] == "password":
        ok = clipboard.copy(entry["value"])
        if ok:
            console.print(f"[green]Copied to clipboard:[/green] [bold]{name}[/bold]")
        else:
            err_console.print("[yellow]Clipboard unavailable. Install xclip or xsel on Linux.[/yellow]")
            console.print(entry["value"])
    else:
        console.print(entry["value"])

    if entry.get("notes"):
        console.print(f"[dim]Notes: {entry['notes']}[/dim]")


@app.command(name="search")
def search_cmd(
    query: Annotated[Optional[str], typer.Argument(help="Initial search query")] = None,
    entry_type: Annotated[Optional[str], typer.Option("--type", "-t", help="Filter by type")] = None,
) -> None:
    """Interactively search the vault (fuzzy, live results)."""
    if entry_type:
        _type_arg(entry_type)
    key = _unlock()

    from .search import run_search
    chosen = run_search(key, initial_type=entry_type)

    if chosen is None:
        console.print("[dim]Cancelled.[/dim]")
        return

    if chosen["type"] == "password":
        ok = clipboard.copy(chosen["value"])
        if ok:
            console.print(f"[green]Copied to clipboard:[/green] [bold]{chosen['name']}[/bold]")
        else:
            err_console.print("[yellow]Clipboard unavailable.[/yellow]")
            console.print(chosen["value"])
    else:
        console.print(chosen["value"])

    if chosen.get("notes"):
        console.print(f"[dim]Notes: {chosen['notes']}[/dim]")


@app.command(name="list")
def list_cmd(
    entry_type: Annotated[Optional[str], typer.Option("--type", "-t", help="Filter by type")] = None,
) -> None:
    """List all entries in the vault."""
    if entry_type:
        _type_arg(entry_type)
    key = _unlock()

    entries = store.list_entries(key)
    if entry_type:
        entries = [e for e in entries if e["type"] == entry_type]

    if not entries:
        console.print("[dim]No entries found.[/dim]")
        return

    table = Table(show_header=True, header_style="bold cyan")
    table.add_column("Type", style="green", width=10)
    table.add_column("Name", style="bold")
    table.add_column("Created", style="dim")

    for e in sorted(entries, key=lambda x: (x["type"], x["name"])):
        table.add_row(e["type"], e["name"], e.get("created_at", "")[:10])

    console.print(table)


@app.command()
def delete(
    name: Annotated[str, typer.Argument(help="Entry name to delete")],
    yes: Annotated[bool, typer.Option("--yes", "-y", help="Skip confirmation")] = False,
) -> None:
    """Delete an entry from the vault."""
    key = _unlock()
    if not yes:
        typer.confirm(f"Delete '{name}'?", abort=True)
    removed = store.delete_entry(key, name)
    if removed:
        console.print(f"[green]Deleted[/green] [bold]{name}[/bold]")
    else:
        err_console.print(f"[red]Not found:[/red] {name}")
        raise typer.Exit(1)


@app.command()
def lock() -> None:
    """Clear the session cache (lock the vault)."""
    session.clear_session()
    console.print("[yellow]Session cleared. Vault locked.[/yellow]")
