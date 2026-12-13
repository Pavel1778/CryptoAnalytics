"""Оформление консольного интерфейса CryptoAnalytics (библиотека rich).

Единый стиль всех экранов: заголовок, панели, компактные таблицы, статусы.
При отсутствии rich модуль деградирует до обычного текста, не ломая программу.
"""
from __future__ import annotations

try:
    from rich.console import Console
    from rich.panel import Panel
    from rich.table import Table
    from rich.text import Text
    from rich import box
    from rich.progress import Progress, SpinnerColumn, TextColumn
    _RICH = True
except Exception:  # pragma: no cover - fallback
    _RICH = False

APP_TITLE = "Сравнительный анализ криптовалют"
APP_SUBTITLE = "Консольный скрипт · исторические дневные данные"

_console = None


def console():
    global _console
    if _console is None:
        _console = Console(highlight=False) if _RICH else None
    return _console


def is_rich():
    return _RICH


# ---------------------------------------------------------------------------
# Базовые элементы
# ---------------------------------------------------------------------------
def header():
    """Красивый заголовок приложения."""
    if not _RICH:
        print("=" * 50)
        print(f"{APP_TITLE.center(50)}")
        print(APP_SUBTITLE.center(50))
        print("=" * 50)
        return
    text = Text(APP_TITLE, style="bold white")
    text.append("\n")
    text.append(APP_SUBTITLE, style="cyan")
    console().print(Panel(text, box=box.ROUNDED, border_style="cyan",
                          padding=(0, 2), expand=False))


def info_panel(rows, title="ИНФОРМАЦИЯ", border="blue"):
    """Панель «ключ: значение»."""
    if not _RICH:
        print(f"--- {title} ---")
        for k, v in rows:
            print(f"  {k}: {v}")
        return
    table = Table.grid(padding=(0, 2))
    table.add_column(justify="left", style="dim")
    table.add_column(justify="left")
    for k, v in rows:
        table.add_row(str(k), str(v))
    console().print(Panel(table, title=f"[bold]{title}[/bold]",
                          border_style=border, box=box.ROUNDED, expand=False))


def message(text, kind="info"):
    """Стилизованное сообщение (info / success / warn / error)."""
    if not _RICH:
        prefix = {"info": "•", "success": "✓", "warn": "!", "error": "✗"}.get(kind, "•")
        print(f"{prefix} {text}")
        return
    styles = {"info": "cyan", "success": "green", "warn": "yellow", "error": "red"}
    icons = {"info": "•", "success": "✓", "warn": "!", "error": "✗"}
    style = styles.get(kind, "cyan")
    console().print(f"[{style}]{icons.get(kind, '•')}[/{style}] {text}")


def success(text):
    message(text, "success")


def warn(text):
    message(text, "warn")


def error(text):
    message(text, "error")


def rule(title=""):
    if _RICH:
        console().rule(f"[dim]{title}[/dim]" if title else "", style="dim")
    else:
        print(f"\n--- {title} ---" if title else "-" * 40)


# ---------------------------------------------------------------------------
# Таблицы
# ---------------------------------------------------------------------------
def table(columns, rows, title=None, justify=None, wide=False, no_wrap=True):
    """Аккуратная таблица. columns — список (заголовок, ключ или None)."""
    if not _RICH:
        if title:
            print(f"\n{title}")
        header_line = " | ".join(c[0] for c in columns)
        print(header_line)
        for r in rows:
            print(" | ".join(str(v) for v in r))
        return
    t = Table(box=box.SIMPLE_HEAVY, title=title, title_style="bold",
              header_style="bold cyan", expand=wide, show_edge=False)
    for idx, (label, _key) in enumerate(columns):
        align = "right" if (justify and justify[idx] == "r") else "left"
        t.add_column(label, justify=align, no_wrap=no_wrap,
                     overflow="ellipsis" if no_wrap else "fold")
    for r in rows:
        t.add_row(*[str(v) for v in r])
    console().print(t)


def kv_summary(title, items, border="blue"):
    """Компактная сводка «показатель — значение» в панели."""
    info_panel(items, title=title, border=border)


# ---------------------------------------------------------------------------
# Индикатор загрузки (контекстный менеджер)
# ---------------------------------------------------------------------------
class spinner:
    """Контекстный менеджер: индикатор загрузки или обычная строка-заглушка."""

    def __init__(self, text="Загрузка..."):
        self.text = text
        self._progress = None
        self._task = None

    def __enter__(self):
        if _RICH:
            self._progress = Progress(
                SpinnerColumn(),
                TextColumn("[cyan]{task.description}"),
                console=console(), transient=True)
            self._progress.start()
            self._task = self._progress.add_task(self.text, total=None)
        else:
            print(f"... {self.text}")
        return self

    def update(self, text):
        if _RICH and self._progress and self._task is not None:
            self._progress.update(self._task, description=text)

    def __exit__(self, *exc):
        if _RICH and self._progress:
            self._progress.stop()
        return False
