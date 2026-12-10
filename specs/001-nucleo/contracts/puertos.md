# Contrato — Puertos del núcleo

`src/fabrica/puertos.py` define estos contratos como `typing.Protocol`. El núcleo (dominio,
aplicación, etapas) depende solo de ellos; `arranque.py` registra las implementaciones
(constitución IX). Cada puerto tiene una batería en `tests/contract/` que toda implementación
nueva tiene que pasar (FR-038).

Las firmas son orientativas; los nombres y responsabilidades son el contrato.

## Etapa

```python
class Etapa(Protocol):
    nombre: str
    def ejecutar(self, ctx: ContextoTrabajo) -> Ok | Reintentar | Bloquear: ...
```

- `ContextoTrabajo` da acceso de lectura al trabajo, la configuración, la unidad y los puertos
  (agente, remoto, gate, almacén, bus). La etapa no escribe `job.json`: devuelve el resultado y
  los cambios, y el orquestador persiste.
- Batería: una etapa idempotente ante reintentos; emite `etapa_iniciada`/`etapa_terminada` a
  través del orquestador.

## Agente

```python
class Agente(Protocol):
    def ejecutar(self, pedido: PedidoAgente, log: Path) -> RespuestaAgente: ...
```

- `PedidoAgente`: `rol`, `modelo`, `prompt`, `cwd`, `dirs_extra` (escritura del informe),
  `herramientas_permitidas`, `herramientas_denegadas`, `sesion_a_retomar | None`.
- `RespuestaAgente`: `ok`, `sesion`, `texto_final`, `tokens_entrada`, `tokens_salida`,
  `tokens_cache`, `costo_usd`, `duracion_s`, `error | None`.
- Escribe el log en vivo en `log` mientras corre.
- Batería: corre sin credenciales del host en su entorno; un intento de `git push` falla; el
  consumo viene completo; un error del agente se devuelve como `ok=False`, sin excepción.

## RepositorioRemoto

```python
class RepositorioRemoto(Protocol):
    def buscar_pr(self, rama: str) -> PR | None: ...
    def abrir_pr_borrador(self, rama: str, base: str, titulo: str, cuerpo: str) -> PR: ...
    def comentar(self, pr: PR, cuerpo: str, marcador: str) -> None: ...   # idempotente por marcador
    def marcar_listo(self, pr: PR) -> None: ...                           # idempotente
    def estado_pr(self, pr: PR) -> Literal["abierto", "mergeado", "cerrado"]: ...
```

- El push lo hace `infra/git.py` desde el orquestador, no este puerto.
- No hay método para aprobar ni hacer merge (FR-019).
- Batería: dos `abrir_pr_borrador` sobre la misma rama devuelven el mismo PR; dos `comentar` con
  el mismo marcador dejan un comentario.

## Gate

```python
class Gate(Protocol):
    def correr(self, comandos: list[Comando], cwd: Path, log: Path) -> ResultadoGate: ...
```

- `ResultadoGate`: `ok`, por comando `{nombre, codigo, duracion_s, expiro}`.
- Corre en orden y se detiene en el primer fallo; un tiempo agotado cuenta como fallo.
- La misma implementación ejecuta preparación y pruebas puntuales.

## Revisor y Checklist

```python
class Revisor(Protocol):
    nombre: str
    def revisar(self, ctx: ContextoRevision) -> InformeRevision: ...

class Checklist(Protocol):
    nombre: str
    def aplica(self, diff: Diff) -> bool: ...
    def preguntas(self) -> list[str]: ...
```

- MVP: un revisor general que usa el puerto `Agente` con rol `revisor`; sin checklists
  registrados. La validación de citas y contraste es del dominio, no del revisor.

## AlmacenEstado

```python
class AlmacenEstado(Protocol):
    def cargar(self, id: str) -> Trabajo | None: ...
    def guardar(self, trabajo: Trabajo) -> None: ...          # atómico
    def listar(self) -> list[str]: ...
    def agregar_evento(self, evento: Evento) -> None: ...     # solo agregar
    def eventos(self, id: str | None = None) -> Iterator[Evento]: ...
    def agregar_consumo(self, registro: Consumo) -> None: ...
    def carpeta(self, id: str) -> Path: ...                   # logs y rondas
```

- Batería: guardar y cargar devuelve lo mismo; un corte durante `guardar` deja la versión
  anterior intacta; los eventos se leen en orden.

## BusEventos

```python
class BusEventos(Protocol):
    def publicar(self, evento: Evento) -> None: ...
    def suscribir(self, fn: Callable[[Evento], None]) -> None: ...
```

- La implementación del MVP guarda cada evento en el almacén y llama a los suscriptores en el
  mismo proceso (log de consola). El tablero, en otro proceso, lee `eventos.jsonl`.
