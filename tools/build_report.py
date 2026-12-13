"""Сборка отчёта REPORT.docx из REPORT.md.

Запуск: python3 tools/build_report.py
Требуется пакет pypandoc-binary (см. requirements.txt).
"""

from pathlib import Path

import pypandoc

BASE = Path(__file__).resolve().parent.parent
SOURCE = BASE / "REPORT.md"
OUTPUT = BASE / "REPORT.docx"


def build():
    pypandoc.convert_file(
        str(SOURCE),
        "docx",
        outputfile=str(OUTPUT),
        extra_args=[
            "--standalone",
            f"--resource-path={BASE}",
        ],
    )
    print(f"Отчёт сохранён: {OUTPUT}")


if __name__ == "__main__":
    build()
