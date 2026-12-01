# AgroDecide — Diagrama Entidad-Relación

Diagrama de las entidades principales y sus relaciones, por dominio. Las
tablas de catálogo (estados, unidades, tipos) y las de unión puras se
omiten aquí para legibilidad; el detalle completo de columnas, llaves y
restricciones está en `database/schema.sql` y en el diccionario de datos.

Cardinalidades en notación crow's-foot: `||--o{` = uno a muchos,
`}o--o{` = muchos a muchos (resuelto con tabla de unión).

```mermaid
erDiagram
    users ||--o{ farm_members : integra
    users ||--o{ refresh_tokens : posee
    users }o--o{ roles : tiene
    roles }o--o{ permissions : otorga

    locations ||--o{ farms : ubica
    farms ||--o{ farm_members : incluye
    farms ||--o{ plots : contiene
    plots ||--o{ plants : agrupa
    plots ||--o{ plot_soil_profiles : perfila

    crops ||--o{ crop_varieties : clasifica
    crop_varieties ||--o{ crop_cycles : siembra
    plots ||--o{ crop_cycles : aloja
    crop_cycles ||--o{ crop_stage_history : progresa
    crop_cycles ||--o{ harvests : produce
    crop_varieties ||--o{ crop_requirements : exige

    locations ||--o{ monitoring_stations : situa
    monitoring_stations ||--o{ station_plot_assignments : asigna
    plots ||--o{ station_plot_assignments : recibe
    devices ||--o{ sensors : integra
    devices ||--o{ device_deployments : despliega
    plots ||--o{ device_deployments : monitorea
    monitoring_stations ||--o{ monitoring_periods : define

    monitoring_stations ||--o{ hourly_weather_observations : registra
    monitoring_stations ||--o{ daily_weather_observations : resume
    hourly_weather_observations ||--o{ hourly_soil_measurements : incluye
    daily_weather_observations ||--o{ daily_soil_measurements : incluye
    soil_depth_layers ||--o{ hourly_soil_measurements : estratifica
    soil_depth_layers ||--o{ daily_soil_measurements : estratifica

    device_deployments ||--o{ iot_observations : emite
    plants ||--o{ iot_observations : asocia
    iot_observations ||--|| power_measurements : consume
    iot_observations ||--o{ telemetry_packets : transmite
    gateways ||--o{ telemetry_packets : enruta

    devices ||--o{ calibrations : calibra
    sensors ||--o{ calibrations : ajusta
    devices ||--o{ maintenance_records : mantiene
    operators ||--o{ calibrations : ejecuta

    plots ||--o{ field_events : ocurre
    crop_cycles ||--o{ field_events : documenta
    crop_cycles ||--o{ agricultural_tasks : planifica
    event_types ||--o{ field_events : tipifica

    farms ||--o{ financial_transactions : mueve
    financial_categories ||--o{ financial_transactions : clasifica
    currencies ||--o{ financial_transactions : denomina
    financial_transactions ||--o{ transaction_allocations : asigna
    crop_cycles ||--o{ transaction_allocations : imputa
    farms ||--o{ sales : vende
    sales ||--o{ sale_items : detalla
    harvests ||--o{ sale_items : comercializa
    farms ||--o{ customers : atiende
    farms ||--o{ suppliers : contrata

    farms ||--o{ warehouses : almacena
    product_categories ||--o{ products : agrupa
    warehouses ||--o{ inventory_movements : registra
    products ||--o{ inventory_movements : mueve

    users ||--o{ conversations : inicia
    conversations ||--o{ messages : contiene
    messages ||--o{ question_requests : origina
    question_requests ||--o{ ai_execution_runs : ejecuta
    ai_models ||--o{ ai_execution_runs : usa
    ai_execution_runs ||--o{ question_answers : produce
    knowledge_sources ||--o{ knowledge_documents : publica
    knowledge_documents ||--o{ knowledge_chunks : fragmenta
    question_answers }o--o{ knowledge_chunks : cita
    ai_execution_runs ||--o{ tool_executions : invoca
    tool_definitions ||--o{ tool_executions : define

    users ||--o{ client_devices : registra
    client_devices ||--o{ synchronization_batches : sincroniza
    synchronization_batches ||--o{ synchronization_operations : agrupa
    synchronization_operations ||--o{ synchronization_conflicts : detecta

    import_batches ||--o{ import_records : contiene
    quality_control_rules ||--o{ quality_control_results : evalua
    iot_observations ||--o{ quality_control_results : verifica
    users ||--o{ audit_logs : audita
```

## Relaciones clave y por qué existen

- **Aislamiento por finca:** `farm_members` vincula `users` y `farms`; toda
  consulta de un agricultor se filtra por sus fincas (autorización a nivel de
  recurso).
- **Series de tiempo:** `hourly_weather_observations` y
  `iot_observations` llevan `observed_at` indexado junto con la estación o el
  despliegue para consultas temporales eficientes.
- **Telemetría desacoplada de la observación:** una `iot_observations` puede
  tener varios `telemetry_packets` (reintentos). Nunca se borra una observación
  local porque su transmisión falle.
- **Finanzas auditables:** la utilidad **no** se almacena; se calcula desde
  `financial_transactions` y `sale_items` (ver vistas). Las asignaciones a
  ciclos nunca exceden el monto de la transacción (trigger).
