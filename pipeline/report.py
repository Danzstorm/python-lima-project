"""Write docs/estado.md: a short report about the current data."""

from pathlib import Path

from pipeline.query import run_query

FENCE = "`" * 3
REPORT = Path(__file__).parent.parent / "docs" / "estado.md"

SUMMARY = "SELECT count(*), max(time_lima), max_by(magnitude, time_lima) FROM earthquakes"
MONTHS = """
    SELECT strftime(month, '%m/%y'), total FROM (
        SELECT date_trunc('month', time_lima) AS month, count(*) AS total
        FROM earthquakes GROUP BY 1 ORDER BY 1 DESC LIMIT 12
    ) ORDER BY month
"""


def make_report():
    total, latest, magnitude = run_query(SUMMARY)[1][0]
    months = run_query(MONTHS)[1]
    labels = ", ".join(f'"{month}"' for month, _ in months)
    highest = max(count for _, count in months)
    values = ", ".join(str(count) for _, count in months)
    return f"""# Estado de los datos

Este archivo se genera solo. No lo edites a mano.

| Dato | Valor |
|---|---|
| Sismos en la base | {total} |
| Sismo más reciente | {latest:%d/%m/%Y %H:%M} (hora de Lima) |
| Magnitud del más reciente | {magnitude:.1f} |

{FENCE}mermaid
xychart-beta
    title "Sismos de magnitud 4 o más, últimos 12 meses"
    x-axis [{labels}]
    y-axis "Sismos" 0 --> {highest}
    bar [{values}]
{FENCE}

El último mes puede estar incompleto.
"""


if __name__ == "__main__":
    REPORT.write_text(make_report(), encoding="utf-8", newline="\n")
    print(f"Report saved to {REPORT}")
