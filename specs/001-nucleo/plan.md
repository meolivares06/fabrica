# Implementation Plan: Núcleo de la Fábrica de PRs (MVP)

**Branch**: `001-nucleo-plan` | **Date**: 2026-12-10 | **Spec**: [spec.md](spec.md)

**Input**: Feature specification from `specs/001-nucleo/spec.md`

## Summary

Una herramienta de línea de comandos en Python (`fabrica`) que, desde el checkout de un
proyecto, toma una unidad de un `tasks.md` aprobado (una historia o una fase sin historia) y la
lleva a un PR listo para revisión humana. Recorre un pipeline declarado en `.fabrica/fabrica.toml`:
preparar el worktree, comprobar el gate sobre la base, construir con un agente bajo TDD estricto,
verificar con evidencia de git, correr el gate, publicar el PR en borrador, revisar con un agente
sin contexto, corregir y marcar listo. El núcleo depende de contratos (puertos) con una
implementación cada uno: Claude Code (`claude -p`), GitHub (`gh`), comandos de shell, archivos
JSON. Todo lo observable sale de eventos de dominio que alimentan `status` y un tablero HTML
local. Sin dependencias de ejecución fuera de la biblioteca estándar.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: ninguna en ejecución (biblioteca estándar: `tomllib`, `subprocess`,
`argparse`, `json`, `http.server`). Herramientas externas invocadas: `git`, `gh`, `claude`
(Claude Code CLI). Desarrollo: `uv`, `pytest`, `ruff`, `mypy`.

**Storage**: archivos en `.fabrica/estado/<trabajo>/` del proyecto objetivo (`job.json`,
`eventos.jsonl`, `consumo.jsonl`, logs, rondas), ignorados por git.

**Testing**: pytest. Unitarias para la lógica de dominio (parser, TDD, debilitamiento, citas,
veredicto); de contrato por puerto (batería reutilizable); de integración con repos git reales
en carpetas temporales y dobles de `claude` y `gh` (scripts falsos en el `PATH`); una prueba
manual de punta a punta en el piloto Angular (quickstart).

**Target Platform**: Windows 11 y Linux/macOS, en la máquina de la persona operadora.

**Project Type**: CLI (paquete instalable con `uv tool install`) con servidor HTTP local de solo
lectura.

**Performance Goals**: el overhead de la fábrica es despreciable frente a agentes y gate; el log
llega al tablero en < 3 s (SC-006).

**Constraints**: sin dependencias de ejecución; IDs de modelo solo en configuración; el tablero
escucha solo en `127.0.0.1`; los agentes corren sin credenciales del host ni herramientas de
publicación; sin contenedores (D-13).

**Scale/Scope**: una ejecución activa por proyecto y máquina; unidades de hasta un PR revisable
(~300–500 líneas); decenas de trabajos en el historial local.

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

| Principio | Cómo lo cumple el diseño | Estado |
|---|---|---|
| I. El orquestador verifica | Etapa `verificar` con evidencia de git (FR-013) y validación de citas dentro de `revisar`; ninguna decisión se toma con el texto del agente | ✅ |
| II. Agentes sin efectos externos | Entorno filtrado y herramientas denegadas (research R-3); solo `RepositorioRemoto` publica | ✅ |
| III. Revisor sin contexto | Sesión nueva de `claude -p`, sin `--resume` del builder; recibe diff, spec, plan y estándares; detección de cambios en el worktree (FR-024) | ✅ |
| IV. Sin supuestos | `Bloquear(motivo, pregunta)`; `rework` guarda la respuesta; topes 3/2 en el orquestador | ✅ |
| V. TDD estricto | Trailer `TDD:` + clasificación por archivos + ejecución en cada commit (R-6); la fábrica misma se implementa rojo → verde → refactor | ✅ |
| VI. Estado reanudable | `job.json` atómico tras cada etapa; marcadores en el host (R-8, R-9) | ✅ |
| VII. Las personas deciden | Aprobación del plan en `run`; nunca `gh pr merge` ni aprobación; ramas desde la base | ✅ |
| VIII. Motor separado | Todo lo de Angular en `.fabrica/fabrica.toml`; el motor no contiene comandos ni extensiones; ejemplo en `examples/angular/` | ✅ |
| IX. Abierta a extensión | Puertos `typing.Protocol`; registro de etapas; pipeline en TOML; CLI → casos de uso; `status`/tablero desde eventos | ✅ |
| X. Simplicidad | Una implementación por puerto; sin dependencias de ejecución; sin entry points de plugins | ✅ |
| Restricciones técnicas | Python, `uv tool install`, modelos por rol en config + env, consumo por ejecución, tablero local de solo lectura | ✅ |

Sin violaciones: no hace falta *Complexity Tracking*.

**Re-check post-diseño**: el modelo de datos, los contratos y el quickstart mantienen la tabla
sin cambios. Riesgo anotado: el aislamiento de credenciales sin contenedor depende del mismo
usuario del sistema (R-3); queda como `shortcut:` documentado, conforme a D-13.

## Project Structure

### Documentation (this feature)

```text
specs/001-nucleo/
├── plan.md              # Este archivo
├── research.md          # Fase 0
├── data-model.md        # Fase 1
├── quickstart.md        # Fase 1
├── contracts/           # Fase 1
│   ├── cli.md           # Comandos, argumentos y códigos de salida
│   ├── fabrica-toml.md  # Esquema de .fabrica/fabrica.toml
│   ├── puertos.md       # Contratos del núcleo (Protocols)
│   ├── eventos.md       # Eventos de dominio
│   └── agentes.md       # Entradas y salidas de builder y revisor (informe, hallazgos.json)
└── tasks.md             # Fase 2 (/speckit-tasks)
```

### Source Code (repository root)

```text
pyproject.toml               # paquete fabrica, script `fabrica`, grupo dev
src/fabrica/
├── cli.py                   # argparse → casos de uso; sin lógica
├── arranque.py              # registra implementaciones y etapas (composition root)
├── config.py                # carga y valida .fabrica/fabrica.toml
├── dominio/
│   ├── modelos.py           # Unidad, Tarea, Bloque, Trabajo, Hallazgo, Resultado de etapa…
│   ├── tasks_md.py          # parser de tasks.md y requisitos citados
│   ├── tdd.py               # clasificación de commits y reglas del ciclo
│   ├── debilitamiento.py    # marcadores y pruebas borradas/vaciadas
│   ├── citas.py             # validación de citas y del contraste
│   ├── veredicto.py         # severidades P1–P3 y decisión
│   └── eventos.py           # tipos de eventos de dominio
├── puertos.py               # Protocols: Etapa, Agente, RepositorioRemoto, Gate, Revisor,
│                            #   Checklist, AlmacenEstado, BusEventos
├── aplicacion/
│   ├── orquestador.py       # recorre el pipeline, topes, bloqueo, reanudación
│   ├── casos_uso.py         # run, status, rework, merged
│   └── proyecciones.py      # estado de trabajos a partir de eventos (status y tablero)
├── etapas/                  # una clase por etapa del pipeline
│   ├── preparar.py  gate_base.py  construir.py  verificar.py  gate.py
│   └── publicar.py  revisar.py  corregir.py  listo.py
├── adaptadores/
│   ├── claude_code.py       # Agente: claude -p, stream-json, entorno filtrado
│   ├── github_gh.py         # RepositorioRemoto: gh
│   ├── gate_shell.py        # Gate: comandos de shell con timeout
│   ├── almacen_json.py      # AlmacenEstado: job.json, eventos.jsonl, consumo.jsonl
│   └── bus_memoria.py       # BusEventos: en memoria + persistencia en el almacén
├── infra/
│   ├── git.py               # subprocess git: worktree, log, diff, show, checkout, push
│   └── lock.py              # bloqueo por trabajo
├── prompts/                 # prompts base de builder y revisor (el proyecto los amplía)
└── tablero/
    ├── servidor.py          # ThreadingHTTPServer 127.0.0.1 + SSE
    └── index.html           # página sin build

examples/angular/.fabrica/fabrica.toml   # ejemplo para el proyecto Angular (FR-003)
.fabrica/fabrica.toml                    # configuración propia para el dogfooding (D-5)

tests/
├── unit/                    # dominio y config
├── contract/                # batería por puerto, reutilizable por implementaciones nuevas
├── integration/             # repos git temporales + dobles de claude y gh en el PATH
└── fakes/                   # scripts falsos de claude y gh, repos de ejemplo
```

**Structure Decision**: proyecto único en `src/` con capas explícitas (dominio puro → puertos →
aplicación → etapas/adaptadores → CLI/tablero). `arranque.py` es el único lugar que conoce las
implementaciones concretas (constitución IX). El ejemplo de Angular vive fuera del paquete para
que el motor no contenga nada de ese stack (constitución VIII).

## Orden de implementación sugerido (para `/speckit-tasks`)

1. **Setup**: `pyproject.toml`, uv, ruff, mypy, pytest, `.fabrica/` propio y CI con los mismos
   comandos del gate.
2. **Fundamentos**: modelos, puertos, eventos, `config.py`, almacén JSON, bus, `infra/git.py`,
   parser de `tasks.md`, orquestador con etapas de prueba, baterías de contrato.
3. **US1** (recorrido hasta PR en borrador): etapas preparar, gate_base, construir, verificar
   (básica), gate, publicar; adaptadores Claude Code, gh y gate de shell; `run`.
4. **US2** (TDD y anti-debilitamiento): `tdd.py`, `debilitamiento.py` y su uso en verificar.
5. **US3** (revisión y corrección): revisar, corregir, listo; citas, contraste, veredicto.
6. **US4** (reanudar, rework, merged, status).
7. **US5** (tablero).
8. **US6** (extensión): etapa de ejemplo registrada fuera del núcleo y prueba de que no cambia el
   núcleo.
9. **Pulido**: ejemplo de Angular completo, quickstart, README.

Cada fase entra por un PR (guía Parte C), con `uv run pytest` en verde antes de abrirlo.
