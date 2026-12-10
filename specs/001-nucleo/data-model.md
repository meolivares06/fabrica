# Data Model — 001-nucleo

Entidades del dominio. Los nombres de campo son los que se guardan en disco (JSON) o se leen de
la configuración (TOML). Las clases de Python son `dataclass(frozen=True)` salvo `Trabajo`, que
se reemplaza entero al cambiar.

## Configuracion (`.fabrica/fabrica.toml`)

Esquema completo en [contracts/fabrica-toml.md](contracts/fabrica-toml.md).

| Campo | Tipo | Regla |
|---|---|---|
| `rama_base` | str | obligatoria |
| `pipeline` | list[str] | nombres registrados; `verificar` antes de `gate` y `publicar`; `revisar` antes de `listo` |
| `preparacion.comandos` | list[Comando] | puede estar vacía |
| `preparacion.depende_de` | list[glob] | archivos que obligan a repetir la preparación |
| `gate.comandos` | list[Comando] | al menos uno |
| `pruebas.globs` | list[glob] | al menos uno (FR-002, US2 esc. 4) |
| `pruebas.marcadores_debilitamiento` | list[regex] | al menos uno |
| `pruebas.puntuales` | list[{glob, comando con `{archivos}`}] | al menos uno |
| `tdd.exentas` | list[glob] | `tasks.md` se agrega siempre |
| `modelos.builder/revisor/planificador` | str | sobrescribibles por `FABRICA_*_MODEL` |
| `agentes.<rol>.prompt` / `estandares` | rutas | relativas a `.fabrica/` |
| `topes.intentos_construccion` / `rondas_correccion` | int | por defecto 3 y 2 |
| `tablero.puerto` | int | por defecto 8765; `FABRICA_BOARD_PORT` manda |

**Comando**: `{nombre: str, cmd: str, timeout_s: int}`.

## Unidad

Lo que corre `run`.

| Campo | Tipo | Regla |
|---|---|---|
| `spec` | str | p. ej. `001` o `001-nucleo` (se resuelve a la carpeta `specs/001-*`) |
| `id` | str | `US1`… o `setup`, `foundational`, `polish` |
| `fase` | int | número de fase en `tasks.md` |
| `titulo` | str | |
| `tareas` | list[Tarea] | en orden de `tasks.md` |
| `requisitos` | list[str] | `FR-`/`SC-` citados por la historia y sus tareas |

## Tarea

| Campo | Tipo | Regla |
|---|---|---|
| `id` | str | `T\d{3,}`, único en `tasks.md` |
| `hecha` | bool | `[X]`/`[x]` |
| `paralela` | bool | `[P]` |
| `historia` | str \| None | `USn` |
| `descripcion` | str | |
| `linea` | int | para mensajes de error |

## Bloque

En el MVP, uno por unidad (FR-006).

| Campo | Tipo | Regla |
|---|---|---|
| `numero` | int | 1 en el MVP |
| `tareas` | list[str] | IDs pendientes de la unidad |
| `rama` | str | `fabrica/<spec>-<unidad>-b<n>` |
| `estado` | enum | `pendiente`, `en_curso`, `listo`, `mergeado`, `bloqueado` |

## Trabajo (`job.json`)

Ejecución de un bloque. ID: `<spec>-<unidad>-b<n>` (p. ej. `001-US1-b1`).

| Campo | Tipo | Regla |
|---|---|---|
| `id` | str | único por proyecto |
| `unidad`, `bloque` | ref | |
| `plan_aprobado_en` | datetime \| None | sin aprobación no se crea rama (FR-007) |
| `pipeline` | list[str] | copiado de la config al crear; no cambia al retomar |
| `etapa_actual` | str | |
| `etapas` | dict[str, EstadoEtapa] | resultado, intento, inicio, fin |
| `intentos_construccion` | int | ≤ tope |
| `ronda` | int | 0 = revisión completa; > 0 = incremental; ≤ tope de correcciones |
| `worktree` | path | |
| `sha_partida` | str | commit de la base al crear la rama |
| `sha_base_verde` | str \| None | base con gate verde (FR-009a), reutilizable |
| `hash_preparacion` | str \| None | hash de `preparacion.depende_de` |
| `sha_revisado` | str \| None | último commit revisado |
| `pr` | {numero, url} \| None | |
| `publicaciones` | dict[str, str] | clave (`push`, `pr`, `comentario-r<n>`, `ready`) → SHA |
| `bloqueo` | {motivo, pregunta?, etapa} \| None | |
| `respuestas` | list[{texto, fecha}] | de `rework` |
| `sesion_revisor` | str \| None | para pedir la corrección del informe (FR-022) |

**Transiciones de estado del bloque**

```text
pendiente ──run + aprobación──▶ en_curso ──listo (PR ready)──▶ listo ──merged──▶ mergeado
                                  │  ▲
                        bloquear  ▼  │ rework
                                bloqueado
```

## ResultadoEtapa

`Ok` | `Reintentar(volver_a: str, motivo: str)` | `Bloquear(motivo: str, pregunta: str | None)`.

## Commit clasificado (dominio TDD)

| Campo | Tipo | Regla |
|---|---|---|
| `sha` | str | |
| `tipo` | `rojo` \| `verde` \| `refactor` \| `exento` | del trailer `TDD:`; `exento` si solo toca exentas |
| `pruebas`, `produccion`, `exentos` | list[path] | clasificación por globs |

Reglas (FR-010a, FR-014a): rojo solo con pruebas; verde/refactor sin pruebas; producción precedida
por rojo; refactor solo tras verde; pruebas del rojo fallan en el rojo y pasan en verde y refactor.

## Hallazgo (`ronda-<n>/hallazgos.json`)

| Campo | Tipo | Regla |
|---|---|---|
| `id` | str | `G-<n>`, único en el trabajo |
| `severidad` | `P1` \| `P2` \| `P3` | P1 y P2 bloquean (FR-023) |
| `estado` | `abierto` \| `resuelto` | |
| `categoria` | str | p. ej. `regla-de-spec`, `estandar`, `prueba`, `seguridad` |
| `archivo`, `linea_inicio`, `linea_fin` | str, int, int | |
| `cita` | str | literal en esas líneas del `sha_revisado` (FR-022) |
| `descripcion`, `esperado` | str | |
| `requiere_tdd` | bool | false solo si no es de comportamiento (FR-026) |
| `ronda`, `sha`, `fecha` | int, str, datetime | de aparición |
| `resuelto_en` | {ronda, sha} \| None | |

Solo el orquestador escribe el archivo definitivo; el revisor entrega su versión y el orquestador
la valida e incorpora (ID duplicado, severidad desconocida o hallazgo borrado = informe inválido).

## Contraste (en el informe del revisor)

Una fila por requisito de la unidad: `{requisito, resultado: cumple|no_cumple|no_aplica,
evidencia}`; `no_cumple` referencia un hallazgo abierto.

## Evento de dominio (`eventos.jsonl`)

`{tipo, trabajo, fecha, datos}`. Tipos y datos en [contracts/eventos.md](contracts/eventos.md).

## Registro de consumo (`consumo.jsonl`)

`{trabajo, bloque, rol, modelo, etapa, sesion, tokens_entrada, tokens_salida, tokens_cache,
costo_usd, duracion_s, fecha}`.
