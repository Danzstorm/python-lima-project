# 06. Automatizar la ingesta

**Objetivo:** que los datos se actualicen solos todos los días, aunque tu computadora esté apagada.

## Concepto: de ejecutarlo a mano a que corra solo

Hasta ahora alguien tenía que acordarse de ejecutar `ingest.py`. **GitHub Actions** presta una computadora en la nube que ejecuta nuestros comandos a una hora fija y luego desaparece.

### El recorrido completo

```mermaid
flowchart LR
    reloj["Reloj<br/>5:17 a. m. Lima"] --> ingest
    boton["Botón manual"] --> ingest
    usgs[("USGS")] --> ingest
    subgraph nube["GitHub Actions"]
        ingest["1. Descargar"] --> base["2. Construir<br/>y validar"] --> pruebas["3. Probar"] --> informe["4. Informe"] --> guardar["5. Guardar"]
    end
    guardar --> repo[("Repositorio<br/>CSV actualizado")]
    repo -->|git pull| app["Tu aplicación"]
```

### ¿Qué pasa si algo falla?

Cada paso corre solo si el anterior terminó bien. Un dato malo nunca llega al repositorio.

```mermaid
flowchart TD
    inicio(["Empieza"]) --> d{"¿Descargó al menos<br/>12 000 sismos?"}
    d -->|No| alto["Se detiene<br/>Quedan los datos anteriores"]
    d -->|Sí| q{"¿Cumple los controles<br/>de calidad?"}
    q -->|No| alto
    q -->|Sí| t{"¿Pasan las pruebas?"}
    t -->|No| alto
    t -->|Sí| c{"¿Cambió algo?"}
    c -->|No| fin(["Termina sin guardar"])
    c -->|Sí| g(["Guarda y sube"])
```

### ¿Quién habla con quién?

```mermaid
sequenceDiagram
    participant A as GitHub Actions
    participant U as USGS
    participant R as Repositorio
    participant P as Aplicación
    A->>U: Sismos desde 1960
    U-->>A: CSV
    A->>A: Validar y probar
    A->>R: Guardar el CSV, si cambió
    P->>R: git pull
    R-->>P: CSV nuevo
    P->>P: Reconstruir DuckDB al abrir
```

### Dos caminos para dos preguntas

| | Histórico | En vivo |
|---|---|---|
| Responde | ¿Cuántos hubo desde 2000? | ¿Hubo sismos hoy? |
| De dónde sale | CSV y DuckDB | USGS, en el momento |
| Cuándo se actualiza | Una vez al día | En cada pregunta |

**¿Por qué descargamos todo y no solo lo nuevo?** El USGS corrige magnitudes y ubicaciones después de publicarlas. Son unos 12 000 sismos: bajarlos completos es más simple y toma también esas correcciones.

## Construcción: `pipeline/report.py`

**1. Las consultas.** Un informe breve para saber de un vistazo si los datos están al día.

✍️ Escribir en `pipeline/report.py`:

```python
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
```

**2. El informe.** El gráfico es solo texto: GitHub lo dibuja.

📋 Pegar en `pipeline/report.py`:

```python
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
```

```text
uv run python -m pipeline.report
```

Debe crear [`docs/estado.md`](estado.md).

## Construcción: la tarea programada

**3. Cuándo se ejecuta.** El formato `cron` usa la hora UTC: en Lima son cinco horas menos. GitHub puede demorarse algunos minutos.

📋 Pegar en `.github/workflows/actualizar-sismos.yml`:

```yaml
name: Actualizar sismos

on:
  schedule:
    - cron: "17 10 * * *" # todos los días a las 5:17 a. m. de Lima (10:17 UTC)
  workflow_dispatch: # también a mano, con un botón

permissions:
  contents: write # para guardar los datos nuevos en el repositorio

concurrency: ingesta # nunca dos a la vez
```

**4. Descargar, validar y probar.** Son los mismos comandos que usas en tu computadora.

📋 Pegar en el mismo archivo:

```yaml
jobs:
  ingesta:
    runs-on: ubuntu-latest
    timeout-minutes: 15
    steps:
      - uses: actions/checkout@v7
      - uses: astral-sh/setup-uv@v10.4.2
      - run: uv sync --frozen

      - name: 1. Descargar del USGS
        run: uv run python -m pipeline.ingest
      - name: 2. Construir la base y validar
        run: uv run python -m pipeline.database
      - name: 3. Ejecutar las pruebas
        run: uv run pytest -q
```

**5. Guardar.** Si los datos no cambiaron, no se guarda nada.

📋 Pegar en el mismo archivo, respetando los espacios del inicio:

```yaml
      - name: 4. Actualizar el informe
        run: |
          uv run python -m pipeline.report
          cat docs/estado.md >> "$GITHUB_STEP_SUMMARY"

      - name: 5. Guardar solo si hubo cambios
        run: |
          git add data/raw/earthquakes.csv docs/estado.md
          if git diff --cached --quiet; then
            echo "Sin cambios"
            exit 0
          fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "chore(data): update earthquakes"
          git pull --rebase
          git push
```

## Punto de control

1. Sube los cambios a GitHub.
2. En tu repositorio, abre **Actions**, elige **Actualizar sismos** y pulsa **Run workflow**.
3. Espera la marca verde y abre la ejecución: al final aparece el informe con su gráfico.

Para traer los datos nuevos a tu computadora:

```text
git pull
```

Recarga la aplicación: reconstruye la base sola cuando el CSV es más nuevo.

## Si algo falla

| Síntoma | Solución |
|---|---|
| No aparece **Run workflow** | El archivo debe estar en la rama principal |
| `Permission denied` o error 403 al guardar | **Settings → Actions → General → Workflow permissions**: elige lectura y escritura |
| `Only ... rows downloaded` | El USGS respondió incompleto. Vuelve a ejecutarlo más tarde |
| `git pull` se queja del CSV | Descarta tu copia: `git checkout -- data/raw/earthquakes.csv` |

GitHub avisa por correo cuando una ejecución falla, según tus preferencias de notificación. En un repositorio público, desactiva las tareas programadas tras 60 días sin actividad.

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| Decidir cuándo detenerse y qué datos no guardar | Escribir el archivo YAML y la expresión `cron` |

Instrucción para pegar:

```text
Explícame línea por línea este archivo de GitHub Actions para alguien que empieza: [pega el YAML].
Dime qué permisos tiene, qué pasa si falla cada paso y a qué hora de Lima se ejecuta.
```

Cómo revisar la respuesta:

- [ ] La hora de Lima es la UTC menos cinco.
- [ ] No hay claves escritas en el archivo.
- [ ] Si la descarga falla, los datos anteriores se conservan.

## Explícalo con tus palabras

1. ¿Por qué validamos antes de guardar y no después?
2. ¿Por qué esta tarea no necesita la clave de Groq?
3. ¿Por qué el agente también consulta al USGS en vivo?

## Ejercicio

Cambia el horario para que corra a las 8:00 p. m. de Lima. ¿Qué expresión `cron` corresponde?

Siguiente: [07. Cierre y retos](07-cierre.md)
