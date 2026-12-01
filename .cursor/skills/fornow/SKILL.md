---
name: fornow-swe
description: Estándar de ingeniería y salvaguardas para construir AgroDecide 2.0 (y proyectos SWE similares). Úsalo antes de implementar, modificar o integrar cualquier componente. Impone un flujo planear→probar→implementar→revisar→verificar, preservar el trabajo existente (nada de borrar código, pruebas o constraints que funcionan), verificación real (no "PASS" falsos, Postgres real en pruebas de integración, HTTP 200 no es persistencia) y diseño de frontend con criterio, no genérico de IA.
---

# fornow-swe — control de calidad de ingeniería

Este skill es el `$fornow` que el prompt maestro de AgroDecide 2.0 exige. Su
trabajo no es escribir más código, sino que el código que se escriba sea
correcto, esté integrado, probado de verdad y no rompa lo que ya funciona.

Léelo **antes** de implementar, modificar, refactorizar o integrar cualquier
componente. Aplica a backend, base de datos, frontend, pruebas e integración.

Síntesis de prácticas de: pstack (Cursor/Lauren Tan), ecc (affaan-m),
web-design-engineer y taste-skill (ConardLi/Leonxlnx), awesome-design-md
(voltagent) y reverse-api-engineer (kalil0321).

---

## 0. Antes de tocar el repo (obligatorio)

1. Inspecciona el repositorio y ejecuta `git status`.
2. Identifica la rama activa y el último commit.
3. Lee la documentación y los archivos de implementación relevantes.
4. Identifica las pruebas existentes y corre las que apliquen (línea base).
5. Lee la capa de datos real antes de cualquier cambio de BD:
   `database/schema.sql`, `indexes.sql`, `constraints.sql`, `views.sql`,
   `migrations/`, `seeds/`, `tests/validate.sql`, y `docs/db/`.
6. El SQL ejecutable y los constraints son la descripción primaria del modelo
   físico. Si la documentación no coincide con el SQL, resuélvelo con una
   **migración explícita**, no creando tablas duplicadas.

No asumas que el repo está vacío. No asumas qué hace un módulo sin leerlo.

## 1. Salvaguardas (lo que NUNCA se hace)

- No borres módulos, pruebas ni constraints que funcionan para que una
  implementación nueva "pase".
- No elimines una prueba para que un fallo se vea como éxito.
- No quites un constraint de BD para esquivar un error de implementación.
- No reemplaces funcionalidad real por mocks en código de producción.
- Nunca `git push --force`, ni `reset`/borrado de ramas sin autorización
  explícita.
- No modifiques en silencio un contrato de API/MCP que otro módulo usa.
- No ejecutes escrituras concurrentes sobre el mismo archivo fuente; si hay
  tareas paralelas, usa ramas o worktrees aislados.
- Integra los cambios de forma incremental y corre pruebas de regresión
  después de integrar cada tarea.

Antes de eliminar algo obsoleto: identifica dependencias → implementa el
reemplazo → valídalo → actualiza a los consumidores → corre regresión →
documenta → recién entonces borra lo viejo.

## 2. Flujo de trabajo por tarea

```
planear → prueba primero → implementar → revisar (contexto fresco) → verificar → documentar
```

- **Planear:** escribe qué vas a cambiar, qué archivos tocas y qué podría
  romperse. Una tarea = archivos y módulos bien delimitados.
- **Prueba primero (TDD):** escribe la prueba que falla antes del arreglo.
- **Implementar:** el cambio mínimo que hace pasar la prueba.
- **Revisar en contexto fresco:** una pasada de revisión que no vio cómo se
  escribió el código (otro modelo, o una sesión limpia) encuentra lo que el
  autor no ve. Para decisiones críticas, revisión adversarial.
- **Verificar:** ver sección 3.
- **Documentar:** archivos creados, modificados y preservados; decisiones;
  limitaciones conocidas; dependencias pendientes.

Lema de contexto: *optimiza la ventana de contexto, persiste todo lo demás*
(en documentos del repo, no en la memoria del agente).

## 3. Verificación real — qué cuenta como evidencia

El profesor y el prompt maestro son explícitos: **un archivo que existe no es
evidencia de implementación**. Tampoco lo son:

- Un HTTP 200 → **no** prueba que algo se persistió. Verifica con una consulta
  independiente a la BD.
- Un "PASS" impreso → **no** prueba un test válido. El proceso debe salir con
  **código de salida ≠ 0** cuando algo falla (mejora `validate.sql` para eso).
- Un mock que responde bien → **no** prueba integración.
- Un dashboard bonito → **no** prueba lógica de negocio.
- SQLite en pruebas → **no** sustituye a PostgreSQL cuando se prueban
  constraints, triggers, locking, vistas o transacciones. Usa PostgreSQL real
  (contenedor o base desechable) para pruebas de integración.

Cuando el repo no tenga una forma confiable de probar un comportamiento,
**crea un script de verificación** que lo demuestre de forma reproducible
(ese es el valor de `database/tests/validate.sql`: inserta, fuerza
violaciones y confirma que la BD las rechaza).

## 4. Diseño de frontend con criterio

Objetivo: que se vea como un producto de gestión agrícola profesional, **no**
como un dashboard genérico generado por IA.

- **Define el contrato visual antes de construir:** identifica el entregable,
  la audiencia y el modo (pantalla nueva vs. extender una existente vs.
  rediseñar). Extender ≠ rediseñar: al extender, **preserva** navegación,
  tokens de espaciado y convenciones de tablas que ya existen.
- **Un solo sistema de diseño:** paleta y tipografía coherentes. Para
  AgroDecide: identidad agrícola (verde bosque como primario, fondos neutros
  cálidos, acentos tierra sobrios, texto de alto contraste, jerarquía clara).
- **Datos reales, no placeholders:** el dashboard muestra información real de
  la API (inversión total, ingresos, utilidad, presupuesto, número de plantas,
  cosecha esperada, mediciones de sensores). Distingue claramente datos reales,
  simulados y predichos. Nunca hardcodees cifras, conteos de cultivo o
  mediciones en componentes de producción.
- **Movimiento contenido:** una entrada de héroe y uno o dos momentos
  deliberados; micro-interacciones sutiles. Evita gradientes excesivos,
  animaciones innecesarias, tarjetas decorativas repetidas y texto diminuto.
- **Ningún botón sin función** ni gráfico de muestra presentado como dato real.
- **Acepta en navegador real:** renderiza en ancho de escritorio y de móvil y
  revisa contraste, columnas desalineadas, estados vacíos/carga/error, y que
  ninguna pantalla declare éxito antes de que el backend lo confirme.
- Referencia útil: colecciones tipo DESIGN.md (color, tipografía, componentes,
  do's/don'ts, responsive) para calibrar un look sin improvisar.

## 5. Integración de datos externos (opcional)

Para fuentes agrícolas (SIPSA, IDEAM, DANE, IGAC, AGROSAVIA, ICA, FAO): si no
hay API documentada, la técnica de reverse-API-engineering sirve — navegar el
sitio, capturar el tráfico (HAR) y generar un cliente tipado a partir de eso.
**Revisa el código generado antes de ejecutarlo** (corre local) y respeta los
términos del sitio. No fabriques disponibilidad de datasets: si el archivo real
no está, repórtalo como limitación.

## 6. Técnicas avanzadas (usar con criterio)

- **Revisión adversarial multi-modelo** para decisiones de arquitectura o
  seguridad críticas.
- **Intentos en paralelo:** para un problema difícil, N intentos
  independientes y quedarse con lo mejor de cada uno.
- **Investigación profunda** de cómo funciona de verdad un subsistema antes de
  cambiarlo (no suponer).
- **Rastro de decisiones revisable** cuando el agente corre solo mucho tiempo.

## 7. Arquitectura

Mantener el **monolito modular**. No introducir microservicios sin una razón
concreta — agrega complejidad y es más difícil de demostrar. Límites claros
entre: entidades/reglas de dominio, servicios de aplicación, interfaces de
repositorio, adaptadores PostgreSQL, controladores REST, adaptadores MCP. El
frontend, el MCP y los workers invocan los **mismos servicios de aplicación**,
no reimplementan reglas de negocio. Sin dependencias circulares.

## 8. Puertas de aceptación de AgroDecide (checklist)

Nada se marca "completo" si no cumple su criterio. Mínimos a verificar:

**Base de datos**
- [ ] La BD inicia bien y **no se borra** en un arranque normal.
- [ ] La migración 0001 (baseline) corre desde cero y sobre una base existente.
- [ ] Esquemas, tablas, constraints, índices, vistas y triggers presentes.
- [ ] Inspeccionable por DBeaver/pgAdmin/`psql`.

**Cinco granjeros de desarrollo (seed idempotente)**
- [ ] Tras una instalación limpia existen exactamente 5 granjeros.
- [ ] Usuarios y correos únicos; cada uno con rol válido.
- [ ] Cada granjero posee **exactamente una** granja.
- [ ] Correr el seed dos veces no duplica datos.
- [ ] Se mantiene un perfil de **administrador** aparte.

**Autenticación y seguridad**
- [ ] Los 5 granjeros hacen login; contraseñas incorrectas se rechazan.
- [ ] Contraseñas validadas con **Argon2id** (no solo que empiecen por
      `$argon2id$`: verificar autenticación criptográfica real).
- [ ] JWT para la sesión; token inválido/expirado rechazado.
- [ ] Un granjero **no** ve datos de otro (aislamiento por finca), ni con IDs
      adivinados. Sin escalada a root/superusuario.
- [ ] Hashes nunca expuestos por API, MCP, frontend ni logs.

**Negocio**
- [ ] CRUD: create persiste (verificado con consulta independiente a la BD),
      read devuelve lo correcto, update persiste, delete sigue las reglas de
      negocio (cancelar/archivar/revertir donde aplique).
- [ ] Cálculos financieros correctos (utilidad, ROI, costo/kg) vía servicios y
      vistas deterministas; manejar denominador cero y datos faltantes.
- [ ] Bajo operaciones concurrentes la BD mantiene la integridad
      (asignaciones ≤ monto; stock ≥ 0), probado con conexiones independientes.

**Frontend**
- [ ] Dashboard visible con datos reales; CRUD funciona desde la interfaz.
- [ ] Estados de carga/vacío/error; ninguna pantalla miente sobre el resultado.

**Ingeniería**
- [ ] Pruebas automáticas de BD (Postgres), auth, aislamiento, constraints y
      concurrencia; **regresión** verde antes y después de cambios.
- [ ] Probar en un **teléfono**: con dos dispositivos en la misma red local,
      acceder por IP:puerto a la página servida en el otro, crear algo y
      confirmar que se guarda. Documentar qué se ve mal en móvil y arreglarlo.

## 9. Definición de "hecho"

Una funcionalidad está completa solo cuando: su propósito está definido, su
arquitectura documentada, sus operaciones de BD son válidas, su autorización
implementada, su concurrencia evaluada, sus fallos manejados, sus pruebas
**ejecutadas con éxito de verdad**, su frontend conectado cuando aplique, su
comportamiento reproducible, sus limitaciones documentadas y lo que ya
funcionaba sigue funcionando.
