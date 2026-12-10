# Research — 001-nucleo

Decisiones técnicas del plan. Entrada fija del usuario: Python 3.12, uv, pytest, `subprocess`
para git y gh, y una abstracción para llamar a los agentes.

## R-1. Formato de `.fabrica/`

- **Decision**: TOML (`.fabrica/fabrica.toml`), leído con `tomllib` de la biblioteca estándar.
- **Rationale**: viene con Python 3.12, sin dependencias; la fábrica solo lee la configuración,
  no la escribe, así que no hace falta un escritor. Tipos claros (listas, tablas, enteros para
  tiempos máximos). Cierra la decisión abierta de `docs/contexto.md`.
- **Alternatives considered**: YAML (requiere PyYAML y tiene trampas de tipos como `no` →
  `false`); JSON (sin comentarios, incómodo de editar a mano).

## R-2. Invocación de Claude Code (adaptador del puerto `Agente`)

- **Decision**: `claude -p` en modo no interactivo con `--output-format stream-json --verbose`,
  `--model <id del rol>`, `--allowedTools`/`--disallowedTools` por rol,
  `--append-system-prompt-file` con el prompt del rol, `--add-dir <carpeta de la ronda>` para que
  escriba su informe, y `--resume <session-id>` para pedir una corrección en la misma sesión
  (FR-022). Cada línea del stream se escribe en el log del trabajo a medida que llega; el evento
  final `result` trae `session_id`, `usage` y `total_cost_usd`, que van al registro de consumo
  (FR-035).
- **Rationale**: las opciones existen en la CLI instalada (`claude --help`, v2.1.341). El stream
  da el log en vivo del tablero sin otra fuente, y el resultado final da costo y tokens sin
  estimarlos.
- **Alternatives considered**: Agent SDK de Python (dependencia extra y otra superficie que
  mantener; se puede agregar después como segunda implementación del puerto); API directa
  (habría que reimplementar las herramientas de edición y shell).
- **A verificar al implementar**: el modo de permisos exacto que rechaza sin preguntar lo que no
  está en `--allowedTools` (prueba de integración que intenta `git push` y debe fallar).

## R-3. Aislamiento de credenciales sin contenedor (FR-011, FR-043, D-13)

- **Decision**: el adaptador lanza el agente con un entorno filtrado:
  - sin `GH_TOKEN`, `GITHUB_TOKEN`, `GH_ENTERPRISE_TOKEN` ni variables que contengan `TOKEN`,
    `SECRET` o `KEY` salvo las que necesita la CLI del agente;
  - `GH_CONFIG_DIR` apuntando a una carpeta vacía, así `gh` no encuentra la sesión;
  - `GIT_CONFIG_COUNT=1`, `GIT_CONFIG_KEY_0=credential.helper`, `GIT_CONFIG_VALUE_0=` y
    `GIT_TERMINAL_PROMPT=0`, así `git push` no tiene credenciales;
  - `--disallowedTools` con `Bash(git push:*)`, `Bash(gh:*)`, `WebFetch` y `WebSearch`.
- **Rationale**: cumple la constitución v1.1.0 (sin credenciales en el proceso del agente) sin
  contenedor. El orquestador, en cambio, hereda el entorno completo para publicar.
- **Alternatives considered**: contenedor (D-13: opcional a futuro; entra como otra
  implementación del puerto `Agente`).
- **Límite conocido**: el agente corre con el mismo usuario del sistema; podría leer archivos de
  credenciales del disco. Se documenta como `shortcut:` en el adaptador.

## R-4. git y gh

- **Decision**: `subprocess.run([...], check=False, capture_output=True, text=True)` con listas
  de argumentos (sin shell) en dos módulos: `infra/git.py` (worktree, rama, log, diff, show,
  checkout, push) y el adaptador `adapters/github_gh.py` del puerto `RepositorioRemoto`
  (`gh pr create --draft`, `gh pr list --head`, `gh pr comment`, `gh api` para listar
  comentarios, `gh pr ready`, `gh pr view --json state,mergedAt`).
- **Rationale**: pedido del usuario; sin dependencias. Las listas de argumentos evitan problemas
  de comillas en Windows.
- **Alternatives considered**: GitPython / PyGithub (dependencias pesadas para pocas llamadas).
- git local no es un puerto: las pruebas usan repos git reales en carpetas temporales, que es
  más fiel que un doble.

## R-5. Comandos del gate y de preparación

- **Decision**: cada comando de `.fabrica/` es una cadena que se ejecuta con
  `subprocess.run(cmd, shell=True, cwd=worktree, timeout=...)`, guardando salida y código en el
  log del trabajo.
- **Rationale**: `npm`, `npx` y `ng` son `.cmd` en Windows y necesitan shell; los comandos los
  escribe la persona dueña del proyecto (fuente de confianza). El tiempo máximo corta un e2e
  colgado (caso límite).
- **Alternatives considered**: listas de argumentos (rompen `npm` en Windows y no permiten
  `&&`).

## R-6. Verificación TDD commit por commit (FR-010a, FR-014a)

- **Decision**:
  - Cada commit del builder lleva un trailer `TDD: rojo | verde | refactor` (los commits que
    solo tocan rutas exentas o `tasks.md` pueden omitirlo).
  - El orquestador clasifica los archivos de cada commit con los globs de `.fabrica/`
    (`pruebas`, `exentas`; el resto es producción) y exige: rojo = solo pruebas (más exentas);
    verde y refactor = sin pruebas; todo commit con producción tiene un rojo antes; refactor solo
    después de un verde.
  - Para cada par, hace `git checkout --detach <sha>` en el mismo worktree (que está limpio por
    FR-013), corre el comando de pruebas puntuales con los archivos de prueba del rojo y exige
    código ≠ 0 en el rojo y 0 en el verde y en el refactor. Al final vuelve a la rama.
  - Si entre dos commits cambian los archivos que condicionan la preparación (p. ej.
    `package-lock.json`), repite la preparación antes de correr las pruebas.
- **Rationale**: el trailer hace explícita la intención; la clasificación por archivos y la
  ejecución real la verifican sin confiar en el agente. Reusar el worktree conserva
  `node_modules` (ignorado por git) y evita un `npm ci` por commit.
- **Alternatives considered**: un worktree de verificación aparte (exige otra preparación
  completa: lento en Angular); inferir el tipo solo por archivos (no distingue verde de
  refactor).
- **Pruebas puntuales**: `.fabrica/` declara uno o más comandos con un glob y la plantilla
  `{archivos}`, p. ej. unitarias `*.spec.ts` → `npx ng test --watch=false --include {archivos}`
  y e2e `e2e/**/*.spec.ts` → `npx playwright test {archivos}`.

## R-7. Pipeline, etapas y bucles

- **Decision**: el pipeline es una lista de nombres de etapas en `.fabrica/`; cada nombre se
  resuelve en un registro (`dict[str, fábrica de Etapa]`) que se arma al arrancar. Una etapa
  devuelve `Ok`, `Reintentar(volver_a, motivo)` o `Bloquear(motivo, pregunta=None)`. El
  orquestador avanza, vuelve a la etapa indicada o bloquea, y aplica los topes (3 intentos de
  construcción, 2 rondas de corrección) con contadores en el estado.
- **Rationale**: los bucles (gate fallido → construir; hallazgos → corregir → verificar) se
  expresan sin grafo ni motor de flujo. Una etapa nueva es una clase más registrada.
- **Alternatives considered**: grafo de estados declarado (sobreingeniería para el MVP,
  constitución X); entry points de Python (se agregan con el segundo plugin externo).
- **Controles obligatorios** (FR-015): al validar la configuración se exige que `verificar`
  esté antes de `gate` y `publicar`, y que `revisar` esté antes de `listo`. La validación de
  citas y contraste vive dentro de `revisar`, no es una etapa omitible.

## R-8. Estado, eventos y consumo

- **Decision**: por trabajo, una carpeta `.fabrica/estado/<id>/` con:
  - `job.json`: estado reanudable (etapa actual, contadores, SHA de partida y revisado,
    marcadores de publicaciones hechas), escrito de forma atómica (archivo temporal + `replace`);
  - `eventos.jsonl`: registro de eventos de dominio, solo agregar;
  - `consumo.jsonl`: una línea por ejecución de agente;
  - `logs/` y `ronda-<n>/` (informes, `hallazgos.json`, salida del gate).
  `.fabrica/estado/` se agrega al `.gitignore` del proyecto.
- **Rationale**: archivos legibles, sin dependencias, fáciles de inspeccionar y de probar.
  `status` y el tablero leen eventos y logs (FR-039), no `job.json`.
- **Alternatives considered**: SQLite (otra implementación de `AlmacenEstado` cuando haga
  falta).
- **Bloqueo de ejecución** (FR-033): archivo `.fabrica/estado/<id>/lock` creado con
  `os.open(..., O_CREAT | O_EXCL)` con el PID; se libera al salir y se considera huérfano si el
  PID ya no existe.

## R-9. Idempotencia de publicaciones (FR-030)

- **Decision**: antes de cada efecto remoto se consulta el host: PR existente por rama
  (`gh pr list --head`); comentario existente por un marcador oculto
  `<!-- fabrica:trabajo=<id> ronda=<n> -->`; estado draft/ready antes de `gh pr ready`. Además
  `job.json` guarda cada publicación hecha con su SHA.
- **Rationale**: el marcador en el host cubre el caso de un corte justo después de publicar y
  antes de guardar el estado.

## R-10. Tablero

- **Decision**: `http.server.ThreadingHTTPServer` ligado a `127.0.0.1` (puerto
  `FABRICA_BOARD_PORT`, por defecto 8765), una página HTML estática con JS simple y dos fuentes
  Server-Sent Events: eventos de todos los trabajos y log del trabajo elegido, leídos siguiendo
  los archivos (tail) cada 0,5 s.
- **Rationale**: biblioteca estándar, sin build; SSE alcanza para un flujo de una vía. Cumple
  SC-006 (< 3 s).
- **Alternatives considered**: FastAPI/Starlette (dependencia innecesaria para una página de
  solo lectura); WebSockets (bidireccional, no hace falta).

## R-11. CLI y herramientas de desarrollo

- **Decision**: CLI con `argparse` y entry point `fabrica` en `pyproject.toml`
  (`[project.scripts]`), instalable con `uv tool install git+https://github.com/<usuario>/fabrica`.
  Herramientas de desarrollo (grupo `dev` de uv): `pytest`, `ruff` (lint y formato) y `mypy`
  (tipos). El gate de la fábrica es `uv run ruff check`, `uv run mypy src` y `uv run pytest`.
- **Rationale**: `argparse` alcanza para cinco subcomandos sin dependencias. La constitución pide
  lint, tipos y pruebas en el gate.
- **Alternatives considered**: Typer/Click (dependencia por poco beneficio).
- **Dependencias de ejecución**: ninguna fuera de la biblioteca estándar.

## R-12. Lectura de `tasks.md` y requisitos citados

- **Decision**: parser de líneas con dos expresiones regulares: fases
  `^## Phase (\d+): (.+)$` (si el título empieza con `User Story N` es la unidad `USN`; si no,
  la unidad es el primer término del título en minúsculas: `setup`, `foundational`, `polish`) y
  tareas `^- \[( |x|X)\] (T\d{3,})( \[P\])?( \[(US\d+)\])? (.+)$`. Los requisitos del contraste
  son los `FR-\d{3}[a-z]?` y `SC-\d{3}` citados en la sección de la historia en `spec.md` y en las
  tareas del bloque.
- **Rationale**: el formato es el de la plantilla de Spec Kit del repo; un error indica la línea
  (FR-005).

## R-13. Validación de citas (FR-022)

- **Decision**: cada hallazgo trae `archivo`, `linea_inicio`, `linea_fin` y `cita`. El
  orquestador lee el archivo en el commit revisado (`git show <sha>:<archivo>`) y exige que la
  cita, con los espacios normalizados, aparezca dentro de esas líneas.
- **Rationale**: determinista y barato; rechaza paráfrasis y líneas inventadas (SC-003).
