# Contrato — CLI `fabrica`

Se ejecuta desde la raíz del checkout del proyecto objetivo (donde está `.fabrica/`). La CLI solo
traduce argumentos a casos de uso (FR-031).

| Comando | Caso de uso | Efecto |
|---|---|---|
| `fabrica run <spec> <unidad> [--aprobar]` | `run` | Valida config y `tasks.md`, muestra el plan, pide aprobación (o la toma de `--aprobar`), crea o retoma el trabajo y recorre el pipeline |
| `fabrica status [<id>]` | `status` | Lista trabajos (o el detalle de uno) desde los eventos |
| `fabrica rework <id> ["<respuesta>"]` | `rework` | Guarda la respuesta (si hay), quita el bloqueo y retoma desde la etapa bloqueada |
| `fabrica merged <id>` | `merged` | Verifica el merge en el host; marca mergeado y libera el worktree |
| `fabrica board [--puerto N]` | consulta | Sirve el tablero en `http://127.0.0.1:<puerto>` hasta Ctrl+C |

- `<spec>`: número (`001`) o nombre de carpeta (`001-nucleo`) bajo `specs/`.
- `<unidad>`: `US1`, `US2`… o el nombre de una fase sin historia (`setup`, `foundational`,
  `polish`), sin distinguir mayúsculas.
- `run` sobre una unidad con trabajo existente lo retoma (no crea otro).

## Códigos de salida

| Código | Significado |
|---|---|
| 0 | Terminó la etapa final pedida (PR listo, merge registrado, consulta hecha) |
| 1 | Error de uso o de configuración (`.fabrica/` o `tasks.md` inválidos); sin efectos |
| 2 | Trabajo bloqueado (motivo o pregunta en la salida y en `status`) |
| 3 | Otro proceso tiene el trabajo en ejecución (FR-033) |
| 4 | El plan no fue aprobado |

## Salida

- Texto legible para personas en stdout; errores en stderr.
- `status` muestra por trabajo: id, unidad, bloque, etapa, intento/ronda, PR, bloqueo.
