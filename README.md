# fabrica

Fábrica de PRs en Python: toma un `tasks.md` aprobado (Spec Kit) y, con agentes de IA que implementan y revisan, lo lleva hasta PRs pequeños listos para aprobación humana. Un orquestador determinista verifica cada paso y es el único que publica en GitHub.

## Instalación

Requiere Python 3.12+, `uv`, `git`, `gh` autenticado y `claude` (Claude Code CLI) autenticado.

```bash
uv tool install git+https://github.com/<usuario>/fabrica   # o pipx
```

## Uso

En el proyecto objetivo, con su carpeta `.fabrica/` configurada (ejemplo en
[examples/angular/.fabrica/](examples/angular/.fabrica/)):

```bash
fabrica run 001 US2        # plan → aprobación → PR en borrador → revisión
fabrica status             # estado de los trabajos
fabrica rework <id>        # devolver un trabajo bloqueado al builder
fabrica merged <id>        # tras el merge humano: libera el bloque
fabrica board              # tablero local de solo lectura (http://127.0.0.1:8765)
```

Códigos de salida y opciones: [contracts/cli.md](specs/001-nucleo/contracts/cli.md).
Configuración: [contracts/fabrica-toml.md](specs/001-nucleo/contracts/fabrica-toml.md).
Validar la instalación: [quickstart](specs/001-nucleo/quickstart.md).

## Desarrollo

```bash
uv sync
uv run ruff check && uv run mypy src && uv run pytest
```

Decisiones, plan y próximo paso: [docs/contexto.md](docs/contexto.md) · Guía de ejecución: [docs/paso-a-paso.md](docs/paso-a-paso.md)
