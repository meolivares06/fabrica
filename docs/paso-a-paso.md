# Paso a paso

Guía para ejecutar el proyecto completo: primero la fábrica, después el proyecto Angular y, por último, la fábrica implementando el proyecto Angular. Los comandos son para PowerShell en Windows.

Contexto y decisiones: [contexto.md](contexto.md).

> Los ejemplos usan Claude Code como CLI de agentes (decisión abierta D-CLI). Si elegís otra, cambiá `--integration claude` por la que corresponda (por ejemplo `copilot`). Los comandos de Spec Kit se invocan dentro del agente: `/speckit.constitution`, `/speckit.specify`, etc. El nombre exacto puede variar según la integración.

---

## Parte A — Preparar el entorno (una sola vez)

1. **Instalar herramientas**
   ```powershell
   winget install --id Git.Git -e
   winget install --id GitHub.cli -e
   winget install --id astral-sh.uv -e
   winget install --id OpenJS.NodeJS.LTS -e
   uv python install 3.12
   ```
   Instalá también tu CLI de agentes siguiendo su documentación oficial. Cerrá y volvé a abrir la terminal.

2. **Iniciar sesión en GitHub**
   ```powershell
   gh auth login --hostname github.com --git-protocol https --web
   gh auth status
   ```

3. **Instalar Spec Kit** (solo desde el repo oficial `github/spec-kit`; fijá la versión con `@vX.Y.Z` de Releases)
   ```powershell
   uv tool install specify-cli --from git+https://github.com/github/spec-kit.git@vX.Y.Z
   specify version
   specify check
   ```

4. **Cerrar las decisiones abiertas** de `contexto.md` (CLI, modelos, visibilidad del repo, rama base). Anotá cada respuesta en ese archivo.

---

## Parte B — Crear el repo de la fábrica

5. **Inicializar Git y Spec Kit en `factory/`**
   ```powershell
   cd C:\Users\mario\Projects\fabrica\factory
   git init -b main
   specify init --here --integration claude --script ps
   ```
   Si pregunta porque la carpeta no está vacía, confirmá: solo agrega `.specify/` y los comandos del agente.

6. **Agregar `.gitignore`** con al menos: `.venv/`, `__pycache__/`, `*.pyc`, `.pytest_cache/`, `dist/`, `.fabrica/state/`.

7. **Primer commit y repo en GitHub** (privado hasta decidir otra cosa)
   ```powershell
   git add .
   git commit -m "chore: estructura inicial, contexto y Spec Kit"
   gh repo create fabrica --private --source . --push
   ```
   Verificá que **no** se subió `fabrica-de-prs-referencia.md`: tiene que quedar fuera de `factory/`.

8. **Proteger `main`** en GitHub (Settings → Branches): PR obligatorio y sin push directo.

---

## Parte C — Especificar e implementar la fábrica (a mano)

Abrí el agente dentro de `factory/`. Cada paso de Spec Kit genera archivos: revisalos antes de seguir.

9. **Constitución**: `/speckit.constitution` con los principios de `contexto.md`:
   - el orquestador verifica, no confía
   - los agentes no tienen efectos externos
   - revisor independiente
   - prohibido debilitar pruebas
   - citas literales verificadas
   - sin supuestos
   - reintentos con tope
   - corrección con prueba
   - estado reanudable
   - personas en tres momentos
   - motor genérico separado de `.fabrica/`
   - Python 3.12 con uv y pytest

10. **Spec `001-nucleo`**: `/speckit.specify` con la descripción del núcleo (lista en `contexto.md`). Pensala desde ya para un proyecto Angular: gate por comandos declarados, áreas por rutas, preparación de `node_modules` y Playwright.

11. **Aclarar**: `/speckit.clarify`. Respondé todas las preguntas; lo que quede ambiguo acá lo va a adivinar el agente después.

12. **Plan técnico**: `/speckit.plan`. Indicá:
    - CLI con Typer (o argparse)
    - `subprocess` para `git` y `gh`
    - estado en JSON
    - una interfaz `run_agent(rol, prompt, cwd, herramientas)` con un adaptador para tu CLI
    - pruebas con repos Git temporales y agentes simulados

13. **Tareas y consistencia**: `/speckit.tasks` y después `/speckit.analyze`. Corregí lo que marque.

14. **Aprobar las tareas**: rama `001-nucleo`, commit de `specs/001-nucleo/`, PR y merge. Esta es tu primera aprobación humana.

15. **Implementar por fases**: `/speckit.implement`, de a una fase o historia por vez, con un PR por fase. Antes de cada PR, `uv run pytest` tiene que pasar. Revisá y hacé merge vos.

16. **Prueba de humo**: instalá la fábrica desde el repo y corré `fabrica --help` y `fabrica status`.
    ```powershell
    uv tool install git+https://github.com/<usuario>/fabrica
    ```

---

## Parte D — Proyecto Angular (en paralelo con la Parte C)

17. **Crear el repo** fuera de `fabrica\`:
    ```powershell
    cd C:\Users\mario\Projects
    npx @angular/cli@latest new <nombre-app> --routing --style=scss
    cd <nombre-app>
    specify init --here --integration claude --script ps
    ```

18. **Preparación a mano**: la fábrica necesita un gate real.
    ```powershell
    npx ng add @angular-eslint/schematics
    npm init playwright@latest
    ```
    En `package.json`, agregá un script `verify` que corra lint, pruebas unitarias, build y e2e. Creá un workflow de GitHub Actions que ejecute `npm ci` y `npm run verify` en cada PR. Comprobalo:
    ```powershell
    npm run verify
    ```

19. **Subir y proteger**
    ```powershell
    git add .
    git commit -m "chore: proyecto Angular base con verify y CI"
    gh repo create <nombre-app> --private --source . --push
    ```
    Protegé la rama base igual que en el paso 8.

20. **Especificar la app**: `/speckit.constitution` (la de la app, no la de la fábrica), `/speckit.specify`, `/speckit.clarify`, `/speckit.plan`, `/speckit.tasks`, `/speckit.analyze`. Pedí historias **chicas** y que cada tarea nombre sus rutas (`src/app/...`). Aprobá `tasks.md` por PR.

---

## Parte E — Piloto: la fábrica sobre Angular

21. **Configurar `.fabrica/`** en el repo Angular según el esquema que definió `001-nucleo`: gate (`npm ci`, `npm run verify`), rama base, área `frontend` con sus rutas y los prompts de los agentes.

22. **Correr una historia chica**
    ```powershell
    cd C:\Users\mario\Projects\<nombre-app>
    fabrica run 001 US1
    fabrica status
    ```

23. **Revisar el PR** como si fuera de otra persona. Si hace falta, pedí cambios:
    ```powershell
    fabrica rework <id-trabajo> "<qué corregir>"
    ```
    Después hacé merge en GitHub y cerrá el trabajo:
    ```powershell
    fabrica merged
    ```

24. **Anotar lo aprendido** en `factory/docs/piloto.md`: qué falló, tiempo, costo y hallazgos que se escaparon. Convertilo en issues o specs de la fábrica.

---

## Parte F — Régimen

25. La fábrica implementa las historias siguientes de Angular, de a una y en orden.
26. **Dogfooding**: agregá `.fabrica/` al repo `fabrica` (con gate `uv run pytest`) y usá la fábrica para implementar `002-plan-de-bloques` y las specs siguientes.
27. Repetí el ciclo spec → tasks aprobadas → `fabrica run` → revisión → merge.
