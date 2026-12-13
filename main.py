
"""CryptoAnalytics — сравнительный анализ криптовалют."""

import sys

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from modules.data_sources import update_dataset
from modules.pipeline import run_pipeline


console = Console()


def show_structure(structure):
    if not structure:
        return

    table = Table(
        title="Структура исходного датасета",
        box=box.SIMPLE,
        title_style="bold cyan"
    )
    table.add_column("Столбец", style="cyan")
    table.add_column("Тип данных", style="white")

    for column, dtype in structure["dtypes"].items():
        table.add_row(column, dtype)

    console.print(
        f"[dim]Строк: {structure['rows']} · "
        f"столбцов: {len(structure['columns'])}[/dim]"
    )
    console.print(table)


def show_results(result):
    data = result.data

    table = Table(box=box.ROUNDED)
    table.add_column("Показатель", style="cyan")
    table.add_column("Значение", style="white")

    table.add_row(
        "Период",
        f"{data.date.min().date()} — {data.date.max().date()}"
    )
    table.add_row("Записей", str(len(data)))
    table.add_row("Криптовалют", str(data.coin.nunique()))
    table.add_row("Источников", str(data.source.nunique()))
    table.add_row("Графиков", f"{len(result.chart_paths)} из 4")
    table.add_row("Сводка", "results/summary.csv")
    table.add_row("Отчёт", "results/report.txt")
    table.add_row("Время", f"{result.duration_s:.2f} сек.")

    console.print(Panel(
        table,
        title="[bold cyan]CRYPTOANALYTICS[/bold cyan]",
        subtitle="[green]Анализ завершён[/green]",
        border_style="cyan",
        box=box.ROUNDED
    ))

    for path in result.chart_paths:
        console.print(f"[green]✓[/green] {path.name}")


def main():
    if len(sys.argv) > 2 or (
        len(sys.argv) == 2 and sys.argv[1] != "--update"
    ):
        console.print(
            "[yellow]Использование: python3 main.py [--update][/yellow]"
        )
        return 2

    try:
        if len(sys.argv) == 2:
            with console.status(
                "[cyan]Обновление данных Binance и Bitstamp..."
            ):
                updated = update_dataset()

            console.print(
                f"[green]Датасет обновлён: {len(updated)} записей[/green]"
            )

        with console.status("[cyan]Выполняется анализ..."):
            result = run_pipeline()

        show_structure(result.structure)
        show_results(result)
        return 0

    except Exception as error:
        console.print(Panel(
            str(error),
            title="[bold red]Ошибка выполнения[/bold red]",
            border_style="red"
        ))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
