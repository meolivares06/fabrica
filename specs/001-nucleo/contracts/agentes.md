# Contrato — Entradas y salidas de los agentes

Los agentes escriben su resultado en archivos de la carpeta de la ronda
(`.fabrica/estado/<trabajo>/ronda-<n>/`), que reciben con `--add-dir`. El orquestador decide con
esos archivos **validados** y con evidencia de git, nunca con el texto final del agente.

## Builder

**Recibe** (prompt armado por la etapa `construir` o `corregir`):

- tareas del bloque con sus IDs; secciones de `spec.md` que las definen (historia, requisitos
  citados, casos límite); `plan.md`, `data-model.md`, `contracts/` si existen;
- estándares del proyecto (`agentes.builder.estandares`);
- reglas: TDD estricto con trailer `TDD: rojo|verde|refactor` en cada commit; marcar `[X]` en
  `tasks.md` solo al completar una tarea; no tocar nada fuera del alcance; correr solo pruebas
  puntuales; no instalar dependencias; no hacer push;
- en reintentos: el diagnóstico de la verificación o del gate; en `corregir`: los hallazgos
  abiertos que bloquean; tras `rework`: las respuestas de la persona.

**Herramientas**: leer, editar y escribir archivos en el worktree; `git add`, `git commit`,
`git status`, `git diff`, `git log`; los comandos de `pruebas.puntuales`. Denegadas:
`git push`, `gh`, red.

**Entrega** `informe.json`:

```json
{"estado": "hecho", "tareas": ["T012", "T013"], "notas": "…"}
```

o, si le falta una definición (FR-012):

```json
{"estado": "bloqueado", "pregunta": "¿El listado se ordena por fecha o por nombre? FR-014 no lo dice."}
```

## Revisor

**Recibe**: el diff completo contra la base (ronda 0) o desde `sha_revisado` (rondas > 0), los
mismos documentos de spec y plan que el builder, los estándares
(`agentes.revisor.estandares`), la lista de requisitos de la unidad y, en rondas incrementales,
los hallazgos abiertos. **No recibe** nada del builder (FR-020).

**Herramientas**: solo lectura del worktree y escritura en la carpeta de la ronda. Si el worktree
cambia, se bloquea (FR-024).

**Entrega** `revision.json`:

```json
{
  "hallazgos": [
    {"id": "G-1", "severidad": "P1", "estado": "abierto", "categoria": "regla-de-spec",
     "archivo": "src/app/lista/lista.component.ts", "linea_inicio": 42, "linea_fin": 44,
     "cita": "return items.sort((a, b) => a.nombre.localeCompare(b.nombre));",
     "descripcion": "Ordena por nombre; FR-014 pide fecha descendente.",
     "esperado": "Orden por fecha descendente.", "requiere_tdd": true}
  ],
  "contraste": [
    {"requisito": "FR-014", "resultado": "no_cumple", "evidencia": "G-1"},
    {"requisito": "SC-002", "resultado": "cumple", "evidencia": "lista.component.spec.ts: 'ordena por fecha'"}
  ],
  "resumen": "…"
}
```

**Validación del orquestador** (FR-021–FR-023):

1. JSON válido con las claves esperadas; severidades en `P1|P2|P3`; IDs únicos; en rondas
   incrementales, ningún hallazgo previo desaparece.
2. Cada `cita` aparece literal (espacios normalizados) entre `linea_inicio` y `linea_fin` del
   archivo en el commit revisado.
3. Una fila de `contraste` por cada requisito de la unidad; cada `no_cumple` referencia un
   hallazgo abierto.
4. Si falla, se retoma la sesión del revisor una vez con la lista de problemas; si sigue
   inválido, `Bloquear`.
5. Veredicto: cambios pendientes si queda algún `P1` o `P2` abierto.
