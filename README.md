# fabrica

Fábrica de PRs en Python: toma un `tasks.md` aprobado (Spec Kit) y, con agentes de IA que implementan y revisan, lo lleva hasta PRs pequeños listos para aprobación humana. Un orquestador determinista verifica cada paso y es el único que publica en GitHub.

**Estado:** diseño. Todavía no hay código.

- Decisiones, plan y próximo paso: [docs/contexto.md](docs/contexto.md)
- Guía de ejecución: [docs/paso-a-paso.md](docs/paso-a-paso.md)

## Cómo se usará (previsto)

```bash
uv tool install git+https://github.com/<usuario>/fabrica   # o pipx
cd <proyecto-objetivo>          # con su carpeta .fabrica/ configurada
fabrica run 001 US2
```
