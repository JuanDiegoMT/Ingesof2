# Coordinación de entrega — Prototipo 2

**Responsable de coordinación: Integrante 5** · rama `depuracion-docs`

## Tabla de aportes individuales

Debe coincidir con el historial real de Git (`git log --oneline --all`) y con los
PRs de GitHub. Reemplacen los nombres y los números de PR por los reales.

| Integrante | Qué hizo | Evidencia (rama / PR / commits) |
|---|---|---|
| Juan Diego Mendoza Torres | Vistas del cliente y estados de interfaz (`index.html`, `app.html`, `css`, `sensores.js`, `estados.js`) | rama `cliente-vistas` / PR #__ |
| Sergio Tovar Vásquez | Cliente HTTP, autenticación y pruebas del cliente (`config.js`, `api.js`, `auth.js`, `tests/`) | rama `cliente-core` / parte de PR #1 (`f7521f8`) |
| Oscar Daniel Aguas Quiroz | Pruebas unitarias del dominio y dobles de casos de uso (`tests/unit`, `tests/doubles`) | rama `pruebas-backend` / PR #2 (`9f18d9b`) |
| Nicolás Arturo Jaramillo Garrido | Pruebas de integración de la API, cobertura y trazabilidad | rama `cobertura-trazabilidad` / PR #__ |
| Jorge Andrés Hernández García | Breakpoints, mejoras desde el P1, README y coordinación de entrega | rama `depuracion-docs` / PR #__ |

> El detalle completo de lo que hizo cada integrante está en
> [docs/informe-aportes-p2.md](informe-aportes-p2.md).

## Etiqueta de versión

Cuando todos los PRs estén fusionados en `main`, una sola persona crea la
etiqueta sobre el commit final:

```bash
git checkout main
git pull origin main
git tag -a v0.2.0 -m "Prototipo 2: cliente web, pruebas, cobertura y depuración"
git push origin v0.2.0
```

## Video (≤ 5 min, al menos 2 integrantes explicando)

Guion sugerido para repartir entre integrantes:

1. **Intro y arquitectura (Integrante 1 o 2, ~1 min):** qué es AgroDecide, backend
   WSGI + SQLite y cliente web; demo rápida de login y listado de sensores.
2. **Pruebas y dobles (Integrante 3, ~1 min):** mostrar `py -m unittest discover
   -s tests -v` pasando; explicar una prueba con dobles (no se guarda si una
   regla falla).
3. **Integración, cobertura y trazabilidad (Integrante 4, ~1 min):** mostrar el
   reporte HTML de cobertura (dominio 96 %, aplicación 98 %) y la tabla de
   trazabilidad historia → prueba.
4. **Depuración y mejoras (Integrante 5, ~1 min):** recorrer un flujo con
   breakpoints (incluido el condicional y el logpoint), el hallazgo documentado,
   y las mejoras desde el P1.
5. **Cierre (~30 s):** etiqueta `v0.2.0` y resumen de aportes.

> El video debe mostrar al menos **2 integrantes** hablando. Subirlo al medio
> acordado por el curso y enlazarlo aquí: _enlace pendiente_.

## Checklist de cierre

- [ ] Todos los PRs revisados por otro integrante y fusionados a `main`.
- [ ] `py -m unittest discover -s tests -v` pasa (19 pruebas backend).
- [ ] `node --test frontend/tests/` pasa (6 pruebas cliente).
- [ ] Cobertura ≥ 70 % en dominio y aplicación (reporte en `docs/cobertura/`).
- [ ] `docs/breakpoints.md`, `docs/mejoras-p1.md`, `docs/trazabilidad.md` presentes.
- [ ] Sin secretos en el repo (`.env`, tokens).
- [ ] Etiqueta `v0.2.0` creada y empujada.
- [ ] Video grabado y enlazado.
