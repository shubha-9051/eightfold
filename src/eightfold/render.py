

from __future__ import annotations

from typing import Any, TextIO

_TITLE_KEYS = ("full_name", "name", "candidate_id", "id")


def render_profiles(profiles: list[dict], file: TextIO | None = None) -> None:
    from rich.console import Console

    
    console = Console(file=file, legacy_windows=False)
    if not profiles:
        console.print("[dim]No profiles.[/dim]")
        return
    for prof in profiles:
        console.print(_panel(prof))
    console.print(f"[dim]{len(profiles)} profile(s).[/dim]")


def _panel(prof: dict):
    from rich.console import Group
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text

    name = prof.get("full_name") or prof.get("name") or "—"
    ident = str(prof.get("candidate_id") or prof.get("id") or "")

    grid = Table.grid(padding=(0, 2))
    grid.add_column(style="bold cyan", justify="right", no_wrap=True)
    grid.add_column(overflow="fold")
    blocks: list[Any] = [grid]

    for key, value in prof.items():
        if key in _TITLE_KEYS:
            continue
        if key == "overall_confidence":
            grid.add_row("confidence", _conf_bar(float(value)))
        elif key == "provenance" and isinstance(value, list):
            grid.add_row("provenance", _provenance_summary(value))
        elif key == "skills" and isinstance(value, list):
            blocks.append(_block("Skills", _skills_text(value)))
        elif key == "experience" and isinstance(value, list) and _is_dict_list(value):
            blocks.append(_block("Experience", _experience_text(value)))
        elif key == "education" and isinstance(value, list) and _is_dict_list(value):
            blocks.append(_block("Education", _education_text(value)))
        else:
            rendered = _scalar(key, value)
            if rendered is not None:
                grid.add_row(key, rendered)

    title = Text(name, style="bold")
    if ident:
        title.append(f"  {ident}", style="dim")
    return Panel(Group(*blocks), title=title, title_align="left", border_style="blue", padding=(0, 1))



def _is_dict_list(value: list) -> bool:
    return bool(value) and isinstance(value[0], dict)


def _scalar(key: str, value: Any):
    from rich.text import Text

    if value is None or value == [] or value == {}:
        return None  
    if key == "years_experience" and isinstance(value, (int, float)):
        return Text(f"{value} yrs")
    if isinstance(value, dict):
        if all(not isinstance(v, list) for v in value.values()):
           
            joined = ", ".join(str(v) for v in value.values() if v)
            return Text(joined) if joined else None
        
        labels = [k for k, v in value.items() if v]
        return Text(" · ".join(labels)) if labels else None
    if isinstance(value, list):
        return Text(", ".join(str(v) for v in value))
    return Text(str(value))


def _conf_bar(value: float):
    from rich.text import Text

    pct = int(round(value * 100))
    filled = max(0, min(10, round(value * 10)))
    color = "green" if value >= 0.8 else "yellow" if value >= 0.6 else "red"
    t = Text()
    t.append("█" * filled, style=color)
    t.append("░" * (10 - filled), style="dim")
    t.append(f"  {pct}%", style=color)
    return t


def _skills_text(value: list):
    from rich.text import Text

    names = [s.get("name") if isinstance(s, dict) else str(s) for s in value]
    names = [n for n in names if n]
    return Text(", ".join(names) if names else "—")


def _experience_text(value: list):
    from rich.text import Text

    t = Text()
    for i, e in enumerate(value):
        if i:
            t.append("\n")
        company = e.get("company") or "—"
        title = e.get("title") or "—"
        t.append(f"{company}", style="bold")
        t.append(f" — {title}")
        span = _span(e.get("start"), e.get("end"))
        if span:
            t.append(f"  ({span})", style="dim")
    return t


def _education_text(value: list):
    from rich.text import Text

    t = Text()
    for i, e in enumerate(value):
        if i:
            t.append("\n")
        inst = e.get("institution") or "—"
        t.append(inst, style="bold")
        if e.get("degree"):
            t.append(f" — {e['degree']}")
        if e.get("end_year"):
            t.append(f"  ({e['end_year']})", style="dim")
    return t


def _provenance_summary(value: list):
    from rich.text import Text

    sources = sorted({p.get("source", "?") for p in value})
    return Text(f"{len(value)} fields from " + ", ".join(sources), style="dim")


def _block(heading: str, body):
    from rich.console import Group
    from rich.text import Text

    return Group(Text(""), Text(heading, style="bold magenta"), body)


def _span(start: Any, end: Any) -> str:
    if start and end:
        return f"{start} → {end}"
    if start and not end:
        return f"{start} → present"
    if end and not start:
        return str(end)
    return ""
