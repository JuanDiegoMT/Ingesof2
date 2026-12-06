# Imagen del backend de AgroDecide — multi-stage.
# Etapa 1 (build): instala las dependencias en un prefijo aislado.
# Etapa 2 (runtime): imagen slim que solo copia lo necesario y corre como
# usuario no privilegiado.

FROM python:3.12-slim AS build
WORKDIR /app
COPY requirements-2.0.txt .
RUN pip install --no-cache-dir --prefix=/install -r requirements-2.0.txt

FROM python:3.12-slim AS runtime
WORKDIR /app
# Usuario no root para reducir el impacto de una vulnerabilidad.
RUN useradd --system --uid 1001 app
# Dependencias instaladas en la etapa de build.
COPY --from=build /install /usr/local
# Código de la aplicación.
COPY . .
RUN chmod +x docker/entrypoint.sh && chown -R app:app /app
USER app
EXPOSE 8001
ENTRYPOINT ["docker/entrypoint.sh"]
