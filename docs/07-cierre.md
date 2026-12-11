# 07. Cierre y retos

**Objetivo:** explicar el proyecto con tus palabras y hacerlo crecer.

## Concepto: lo que construiste

| Etapa | Archivo | Idea para llevarse |
|---|---|---|
| Obtener | `pipeline/ingest.py` | Nunca destruyas un dato bueno por una descarga mala |
| Limpiar | `pipeline/database.py` | Si un dato incumple una regla, detente |
| Proteger | `pipeline/query.py` | Da el mínimo permiso necesario |
| Automatizar | `.github/workflows/` | Lo repetitivo lo hace la máquina; tú pones los controles |
| Mostrar | `web/` | Cuenta también los límites del dato |
| Actuar | `agent/tools.py` | La IA pide; tu código pone los límites |
| Razonar | `agent/agent.py` | La IA propone; tú verificas |

## Punto de control

Cada integrante explica un archivo en un minuto, sin leer el código.

## Si algo falla

Vuelve al último punto de control que funcionó y repite un solo paso.

## Trabajar con IA

| A mano | Con ayuda de IA |
|---|---|
| Elegir el reto y decidir cuándo está terminado | Un primer borrador y sus pruebas |

Instrucción para pegar:

```text
Actúa como revisor de código. Este es mi archivo [nombre]: [pega el código, nunca tu .env].
Señala como máximo tres problemas reales, del más grave al más leve. Para cada uno, dame un
ejemplo concreto que lo haga fallar. Si no encuentras ninguno, dilo. No reescribas el archivo.
```

Cómo revisar la respuesta:

- [ ] Reproduzco el fallo antes de aceptar que existe.
- [ ] Cambio una cosa a la vez y vuelvo a probar.
- [ ] No compartí claves ni datos personales.

## Explícalo con tus palabras

1. ¿Por qué hay menos sismos registrados en 1960 que en 2020?
2. ¿Qué pasa si se corta internet a mitad de la descarga?
3. ¿Qué impide que el agente borre la tabla?
4. ¿Se puede predecir el próximo sismo con esta base?

## Ejercicio: elige un reto

| Nivel | Reto |
|---|---|
| Inicial | Muestra los diez sismos más fuertes en una tabla |
| Medio | Añade un gráfico de sismos por mes. ¿Existe una «temporada de sismos»? |
| Medio | Escribe cinco preguntas cuya respuesta conozcas y mide cuántas acierta el agente |
| Avanzado | Añade una quinta herramienta que cuente las réplicas: los sismos cercanos en los 30 días posteriores a uno dado |
