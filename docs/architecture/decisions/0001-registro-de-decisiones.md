# ADR 0001 — Registro de decisiones de arquitectura

Las decisiones de arquitectura significativas se documentan aquí, una por
archivo (`NNNN-titulo.md`). Plantilla:

- **Contexto:** situación y fuerzas en juego.
- **Problema:** qué hay que decidir.
- **Alternativas consideradas:** opciones evaluadas.
- **Decisión:** la opción elegida.
- **Justificación:** por qué, con ventajas y desventajas.
- **Riesgos y consecuencias.**
- **Criterios de validación.**

## Decisiones ya tomadas

- **Monolito modular** en lugar de microservicios (menos complejidad, más fácil
  de demostrar; se revisará solo si aparece una razón concreta).
- **PostgreSQL** como base de datos autoritativa de producción, conservando el
  **prototipo SQLite** operativo mientras se construye el adaptador 2.0.
- **Arquitectura hexagonal:** el adaptador PostgreSQL reemplazará a
  `repositorio.py` detrás de la misma interfaz, sin tocar `dominio` ni
  `aplicacion`.
