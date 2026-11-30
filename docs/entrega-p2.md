# Coordinación de entrega — Prototipo 2

**Responsable de coordinación: Integrante 5** · rama `depuracion-docs`

## Tabla de aportes individuales

Debe coincidir con el historial real de Git (`git log --oneline --all`).

| Integrante | Qué hizo | Evidencia (rama / commits) |
|---|---|---|
| Juan Diego Mendoza Torres | Vistas del cliente y estados de interfaz (`index.html`, `app.html`, `css`, `sensores.js`, `estados.js`) | rama `cliente-vistas` |
| Sergio Tovar Vásquez | Cliente HTTP, autenticación y pruebas del cliente (`config.js`, `api.js`, `auth.js`, `tests/`) | rama `cliente-core` (`f7521f8`) |
| Oscar Daniel Aguas Quiroz | Pruebas unitarias del dominio y dobles de casos de uso (`tests/unit`, `tests/doubles`) | rama `pruebas-backend` (`9f18d9b`) |
| Nicolás Arturo Jaramillo Garrido | Pruebas de integración de la API, cobertura y trazabilidad | rama `cobertura-trazabilidad` |
| Jorge Andrés Hernández García | Breakpoints, mejoras desde el P1, README y coordinación de entrega | rama `depuracion-docs` |

> El detalle completo de lo que hizo cada integrante está en
> [docs/informe-aportes-p2.md](informe-aportes-p2.md).

## Etiqueta de versión

Cuando todo el trabajo esté fusionado en `main`, una sola persona crea la etiqueta
sobre el commit final:

```bash
git checkout main
git pull origin main
git tag -a v0.2.0 -m "Prototipo 2: cliente web, pruebas, cobertura y depuración"
git push origin v0.2.0
```

## Checklist de cierre

- [ ] Todo el trabajo revisado por otro integrante y fusionado a `main`.
- [ ] `py -m unittest discover -s tests -v` pasa (19 pruebas backend).
- [ ] `node --test frontend/tests/` pasa (6 pruebas cliente).
- [ ] Cobertura ≥ 70 % en dominio y aplicación (reporte en `docs/cobertura/`).
- [ ] `docs/breakpoints.md`, `docs/mejoras-p1.md`, `docs/trazabilidad.md` presentes.
- [ ] Sin secretos en el repo (`.env`, tokens).
- [ ] Etiqueta `v0.2.0` creada y empujada.
