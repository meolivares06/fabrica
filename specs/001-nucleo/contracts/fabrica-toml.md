# Contrato — `.fabrica/fabrica.toml`

Toda la configuración propia del proyecto (constitución VIII). La fábrica la valida completa
antes de cualquier efecto (FR-002) y rechaza campos desconocidos indicando la ruta del campo.

## Ejemplo de referencia: proyecto Angular

```toml
rama_base = "main"

pipeline = ["preparar", "gate_base", "construir", "verificar", "gate",
            "publicar", "revisar", "corregir", "listo"]

[preparacion]
depende_de = ["package.json", "package-lock.json"]
comandos = [
  { nombre = "dependencias", cmd = "npm ci", timeout_s = 600 },
  { nombre = "navegador", cmd = "npx playwright install chromium", timeout_s = 600 },
]

[gate]
comandos = [
  { nombre = "lint", cmd = "npm run lint", timeout_s = 300 },
  { nombre = "unitarias", cmd = "npm run test:ci", timeout_s = 600 },
  { nombre = "e2e", cmd = "npm run e2e", timeout_s = 900 },
]

[pruebas]
globs = ["src/**/*.spec.ts", "e2e/**/*.spec.ts"]
marcadores_debilitamiento = [
  '\bx(it|describe)\s*\(', '\bf(it|describe)\s*\(',
  '\.(skip|only)\s*\(', '\btest\.fixme\s*\(',
]
puntuales = [
  { glob = "src/**/*.spec.ts", cmd = "npx ng test --watch=false --include {archivos}", timeout_s = 300 },
  { glob = "e2e/**/*.spec.ts", cmd = "npx playwright test {archivos}", timeout_s = 600 },
]

[tdd]
exentas = ["**/*.scss", "**/*.css", "**/*.md", "*.json", "angular.json", "src/assets/**"]

[modelos]
planificador = "claude-opus-5-5"
builder = "claude-sonnet-5-5"
revisor = "claude-opus-5-5"

[agentes.builder]
prompt = "prompts/builder.md"
estandares = ["estandares/angular.md"]

[agentes.revisor]
prompt = "prompts/revisor.md"
estandares = ["estandares/angular.md"]

[topes]
intentos_construccion = 3
rondas_correccion = 2

[tablero]
puerto = 8765
```

## Reglas de validación

| Campo | Obligatorio | Regla |
|---|---|---|
| `rama_base` | sí | no vacía |
| `pipeline` | sí | nombres registrados, sin repetir; `verificar` antes de `gate` y `publicar`; `revisar` antes de `listo` (FR-015) |
| `preparacion.comandos` | no | cada comando con `nombre`, `cmd`, `timeout_s > 0` |
| `gate.comandos` | sí | al menos uno |
| `pruebas.globs` | sí | al menos uno |
| `pruebas.marcadores_debilitamiento` | sí | al menos uno; cada uno compila como regex |
| `pruebas.puntuales` | sí | al menos uno; `cmd` contiene `{archivos}` |
| `tdd.exentas` | no | globs; `tasks.md` siempre es exento |
| `modelos.builder`, `modelos.revisor` | sí | `planificador` opcional en el MVP |
| `agentes.<rol>.prompt`, `estandares` | no | si están, los archivos existen |
| `topes.*` | no | enteros ≥ 1 |
| `tablero.puerto` | no | 1024–65535 |

**Variables de entorno que mandan sobre el archivo**: `FABRICA_BUILDER_MODEL`,
`FABRICA_REVIEWER_MODEL`, `FABRICA_PLANNER_MODEL`, `FABRICA_BOARD_PORT`.

**Estado**: la fábrica escribe en `.fabrica/estado/` y verifica que esté en el `.gitignore` del
proyecto; si no está, lo informa y no arranca (FR-004).

## Dogfooding (`factory/.fabrica/fabrica.toml`)

Mismo esquema con `pytest`: `pruebas.globs = ["tests/**/test_*.py"]`, marcadores
`'@pytest\.mark\.(skip|xfail)'`, `'pytest\.skip\('`, puntuales
`uv run pytest {archivos}`, gate `uv run ruff check`, `uv run mypy src`, `uv run pytest`.
