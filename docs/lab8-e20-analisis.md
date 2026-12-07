# Laboratorio 8 — E20: preguntas de análisis (pipeline de imagen)

Respuestas a las tres preguntas del enunciado (Parte 5 / sección 6 del rol del
Integrante 4). Copiar al PDF de evidencias.

## 1. ¿Por qué se publica la imagen con dos etiquetas, la versión y `latest`?

La etiqueta de **versión** (por ejemplo `v0.8.0`) identifica una publicación
concreta e inmutable: siempre apunta al mismo contenido, aunque después se
publiquen imágenes nuevas. Sirve para saber con exactitud qué se está ejecutando y
para reproducir un despliegue.

La etiqueta **`latest`** es una referencia móvil a la publicación considerada más
reciente. Facilita descargar "lo último" sin tener que conocer el número de
versión, pero por sí sola **no identifica** qué versión concreta se está
ejecutando, porque cambia cada vez que se publica una imagen nueva.

Publicar ambas combina lo mejor de cada una: trazabilidad exacta con la versión y
comodidad de "la más nueva" con `latest`.

## 2. ¿Cuál usaría para desplegar en producción y por qué?

La etiqueta **explícita de versión** (`v0.8.0`). Razones:

- **Reproducibilidad:** el servidor ejecuta exactamente la imagen que se probó y
  aprobó; dos despliegues de la misma versión son idénticos.
- **Control de actualizaciones:** la actualización es una decisión deliberada
  (cambiar de `v0.8.0` a `v0.9.0`), no un efecto secundario de que alguien publicó
  una imagen nueva.
- **Rollback sencillo:** si una versión falla, se vuelve a una versión anterior
  conocida simplemente cambiando la etiqueta.

`latest` no sirve para producción porque es inestable: su contenido cambia cuando
se publica una imagen nueva, de modo que no garantiza qué código corre el servidor
ni permite reproducir el despliegue.

## 3. ¿Qué le falta a este pipeline para desplegar automáticamente en un servidor?

El pipeline actual solo **construye y publica** la imagen en GHCR; no la despliega.
Para un despliegue automático harían falta, como mínimo:

- Una **etapa de despliegue** (job o workflow adicional) que se active tras la
  publicación de la imagen.
- **Acceso seguro al servidor destino** (por ejemplo, SSH o la API del proveedor),
  con las credenciales guardadas como **secretos** del repositorio, nunca en el
  código.
- Pasos para **autenticarse contra el registro**, **descargar la versión
  publicada** y **actualizar o reiniciar** el servicio (por ejemplo,
  `docker compose pull && docker compose up -d`, o un orquestador).
- Una **comprobación de salud** posterior al despliegue (consultar
  `/api/v1/salud`) para confirmar que la nueva versión quedó operativa.
- **Estrategia de rollback** si la comprobación falla, y gestión de la
  **configuración del entorno** (variables y secretos del servidor de producción).

Esta etapa de despliegue es lo que se completará en el Prototipo 3.
