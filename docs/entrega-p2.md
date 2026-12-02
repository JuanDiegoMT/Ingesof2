# Coordinación de entrega — Prototipo 2

**Responsable de coordinación:** Jorge Andrés Hernández García

## Tabla de aportes individuales

Coincide con el historial de Git (`git shortlog -sn`, `git log --format='%h %an %s'`).

| Integrante | Qué hizo | Evidencia |
|---|---|---|
| Juan Diego Mendoza Torres | Base del backend y pruebas de integración de la API (P1); revisión e integración de PR | `8abc567`; merges de PR #1, #2, #4, #5, #6 |
| Sergio Tovar Vásquez | Cliente web con login JWT, CRUD de sensores, estados y 6 pruebas del cliente; esquema y adaptador PostgreSQL | PR #1 (`f7521f8`); PR #4–#6 |
| Oscar Daniel Aguas Quiroz | Respaldo Argon2id; guía inicial de breakpoints, mejoras, cobertura y README del P2 | `69dd5fd`, `9d1eace`, `af2504e`; PR #3 |
| Nicolás Arturo Jaramillo Garrido | 10 pruebas unitarias del dominio y 3 con dobles; ajustes del README e informe | PR #2 (`9f18d9b`); `33204dc`, `0fa9e1d`, `a30db0d` |
| Jorge Andrés Hernández García | Sesión de breakpoints, hallazgo y corrección, estados del cliente, pruebas de regresión, trazabilidad, README, cierre | PR #7 (`72b445e`…`67a3be5`) |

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
- [ ] `py -m unittest discover -s tests -v` pasa (19 pruebas del P2; las de PostgreSQL se saltan sin servidor).
- [ ] `node --test "frontend/tests/*.test.js"` pasa (12 pruebas del cliente).
- [ ] Cobertura ≥ 70 % en dominio y aplicación (reporte en `docs/cobertura/`).
- [ ] `docs/breakpoints.md` con valores observados, `docs/mejoras-p1.md` y `docs/trazabilidad.md` presentes.
- [ ] Sin secretos en el repo (`.env`, tokens).
- [ ] Etiqueta `v0.2.0` creada y empujada sobre el commit final.