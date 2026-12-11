# 00. Preparación

**Objetivo:** tener una carpeta vacía lista para programar.

## Concepto

Un proyecto necesita bibliotecas con versiones concretas. **uv** crea un entorno aislado y anota las versiones exactas en `uv.lock`. Así el código funciona igual en todos los equipos.

## Paso a paso

1. Instala uv.

   Windows (PowerShell):

   ```powershell
   powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
   ```

   macOS y Linux:

   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. Abre una terminal nueva y crea la carpeta:

   ```text
   mkdir sismos
   cd sismos
   ```

3. Inicia el proyecto:

   ```text
   uv init --bare --name sismos --python 3.13
   ```

4. Crea un archivo `.gitignore` con lo que **nunca** se publica:

   ```text
   .env
   .venv/
   __pycache__/
   *.duckdb
   ```

## Punto de control

```text
uv run python -c "print('listo')"
```

Debe mostrar `listo`.

## Si algo falla

| Síntoma | Solución |
|---|---|
| `uv` no se reconoce | Abre una terminal nueva |
| La descarga es lenta | Todos a la vez saturan la red: prepárala antes de clase |

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| Los comandos: son pocos y hay que entenderlos | Explicar un error de instalación |

Instrucción para pegar:

```text
Estoy instalando uv en [Windows/macOS/Linux] y obtengo este error: [pega el error].
Explica la causa en dos frases y dame un solo paso para resolverlo. No propongas pip ni conda.
```

Cómo revisar la respuesta:

- [ ] Entiendo qué hace el comando antes de ejecutarlo.
- [ ] El enlace es del sitio oficial, `astral.sh`.
- [ ] No pide desactivar el antivirus ni usar permisos de administrador.

## Explícalo con tus palabras

1. ¿Por qué no instalamos las bibliotecas para todo el equipo?
2. ¿Por qué `.env` está en `.gitignore`?

## Ejercicio

Abre `pyproject.toml`. ¿Qué dice y quién lo escribió? Vuelve a mirarlo al terminar la lección 02: ¿qué cambió?

Siguiente: [01. Descargar los datos](01-ingesta.md)
