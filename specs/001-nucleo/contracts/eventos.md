# Contrato — Eventos de dominio

Una línea JSON por evento en `.fabrica/estado/<trabajo>/eventos.jsonl`:

```json
{"tipo": "etapa_terminada", "trabajo": "001-US1-b1", "fecha": "2026-12-10T15:04:05Z",
 "datos": {"etapa": "gate", "resultado": "reintentar", "intento": 2, "duracion_s": 184.2,
           "motivo": "e2e: 1 prueba fallida"}}
```

`status` y el tablero se construyen solo con estos eventos y los logs (FR-039). Agregar un tipo
nuevo no rompe a los suscriptores: los tipos desconocidos se ignoran.

| Tipo | Datos |
|---|---|
| `trabajo_creado` | `unidad`, `bloque`, `tareas`, `rama`, `pipeline` |
| `plan_aprobado` | `por` (`terminal` o `--aprobar`) |
| `etapa_iniciada` | `etapa`, `intento`, `ronda`, `log` (ruta relativa) |
| `agente_iniciado` | `etapa`, `rol`, `modelo`, `log` |
| `agente_terminado` | `etapa`, `rol`, `modelo`, `tokens_entrada`, `tokens_salida`, `costo_usd`, `duracion_s`, `ok` |
| `etapa_terminada` | `etapa`, `resultado` (`ok`/`reintentar`/`bloquear`), `intento`, `ronda`, `duracion_s`, `motivo?`, `volver_a?` |
| `pr_abierto` | `numero`, `url`, `rama`, `base` |
| `hallazgo_registrado` | `id`, `severidad`, `categoria`, `ronda` |
| `hallazgo_resuelto` | `id`, `ronda`, `sha` |
| `pr_listo` | `numero`, `sha` |
| `bloqueado` | `etapa`, `motivo`, `pregunta?` |
| `desbloqueado` | `etapa`, `respuesta?` |
| `mergeado` | `numero` |

**Seguridad**: ningún evento lleva prompts, variables de entorno ni tokens (FR-041, FR-042).
