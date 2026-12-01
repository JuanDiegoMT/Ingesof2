# AgroDecide — Reporte de normalización

El esquema cumple **3NF** en todas sus tablas, salvo las excepciones
documentadas abajo. Resumen implementado y verificado en PostgreSQL 16:
90 tablas, 118 llaves foráneas, 39 restricciones UNIQUE, 338 CHECK/NOT NULL,
17 vistas y 175 índices.

## 1FN — Primera forma normal
- Todos los atributos son atómicos; no hay grupos repetidos ni listas en una
  columna. Las mediciones por capa de profundidad se modelan como filas
  (`hourly_soil_measurements`), no como columnas `moisture_0_7`, `moisture_7_28`.
- Cada tabla tiene llave primaria (sustituta `BIGINT GENERATED ALWAYS AS IDENTITY`,
  o compuesta en tablas de unión).

## 2FN — Segunda forma normal
- En las tablas con llave compuesta (`user_roles`, `role_permissions`,
  `farm_members`, `station_components`, `device_components`, `answer_sources`)
  no hay atributos que dependan solo de parte de la llave: son relaciones puras
  o llevan atributos propios de la relación completa (`joined_at`).
- Los códigos de negocio del Excel se preservan como atributos únicos
  (`device_code`, `plot_code`, `station_code`) separados de la llave sustituta.

## 3FN — Tercera forma normal
- No hay dependencias transitivas. Ejemplos:
  - La unidad de un tipo de sensor vive en `units` y se referencia desde
    `sensor_types.unit_id`, no se repite en cada medición.
  - El tipo de suelo vive en `soil_types`; `plot_soil_profiles` lo referencia.
  - El estado de un ciclo, de una tarea, de una entrega de telemetría, etc., se
    normaliza en tablas de catálogo (`crop_cycle_statuses`, `task_statuses`,
    `delivery_statuses`…) en lugar de texto libre repetido.
- **Valores calculados no se almacenan** como campo autoritativo: producción
  neta, utilidad, costo por kilogramo, stock y disponibilidad de telemetría se
  derivan en vistas (`vw_crop_production`, `vw_farm_financial_summary`,
  `vw_crop_profitability`, `vw_inventory_stock`, `vw_telemetry_availability`).

## Excepciones documentadas
- **`JSONB` controlado:** `synchronization_operations.operation_payload` e
  `import_records.original_record` usan JSONB **solo** como sobre de
  sincronización y como copia cruda del origen, respectivamente. No sustituyen al
  modelo normalizado; son metadatos genuinamente variables (spec §18, §19).
- **Relación 1:1 `iot_observations`–`power_measurements`:** se separa la
  telemetría de energía en su propia tabla (misma PK/FK) porque es opcional y de
  dominio distinto; evita columnas nulas masivas en la tabla de observaciones.
- **Preservación histórica:** `crop_cycles` guarda por separado la fecha de
  cosecha esperada y la real (`expected_harvest_date`, `actual_end_date`); los
  datos anómalos del origen se conservan en staging (`import_records`) aunque no
  entren a las tablas operativas.
