-- =====================================================================
-- AgroDecide — Índices de rendimiento (PostgreSQL)
-- PostgreSQL NO indexa automáticamente las llaves foráneas; se crean
-- índices sobre columnas de FK de alto tráfico y sobre las búsquedas
-- por tiempo, estado y fecha más frecuentes (spec §23).
-- Uso:  psql -d agrodecide -f database/indexes.sql
-- =====================================================================

BEGIN;

-- Identidad y membresía
CREATE INDEX IF NOT EXISTS ix_user_roles_role          ON iam.user_roles(role_id);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user      ON iam.refresh_tokens(user_id);
CREATE INDEX IF NOT EXISTS ix_farm_members_user        ON farm.farm_members(user_id);

-- Fincas / parcelas / plantas
CREATE INDEX IF NOT EXISTS ix_farms_location           ON farm.farms(location_id);
CREATE INDEX IF NOT EXISTS ix_plots_farm               ON farm.plots(farm_id);
CREATE INDEX IF NOT EXISTS ix_plants_plot              ON farm.plants(plot_id);

-- Cultivos
CREATE INDEX IF NOT EXISTS ix_varieties_crop           ON crop.crop_varieties(crop_id);
CREATE INDEX IF NOT EXISTS ix_cycles_plot              ON crop.crop_cycles(plot_id);
CREATE INDEX IF NOT EXISTS ix_cycles_variety           ON crop.crop_cycles(variety_id);
CREATE INDEX IF NOT EXISTS ix_cycles_planting_date     ON crop.crop_cycles(planting_date);
CREATE INDEX IF NOT EXISTS ix_harvests_cycle           ON crop.harvests(crop_cycle_id);

-- Infraestructura de monitoreo
CREATE INDEX IF NOT EXISTS ix_sensors_device           ON monitor.sensors(device_id);
CREATE INDEX IF NOT EXISTS ix_deployments_device       ON monitor.device_deployments(device_id);
CREATE INDEX IF NOT EXISTS ix_deployments_plot         ON monitor.device_deployments(plot_id);

-- Observaciones ambientales (series de tiempo)
CREATE INDEX IF NOT EXISTS ix_hourly_station_time      ON env.hourly_weather_observations(station_id, observed_at);
CREATE INDEX IF NOT EXISTS ix_daily_station_date       ON env.daily_weather_observations(station_id, observation_date);
CREATE INDEX IF NOT EXISTS ix_hourly_soil_layer        ON env.hourly_soil_measurements(depth_layer_id);
CREATE INDEX IF NOT EXISTS ix_daily_soil_layer         ON env.daily_soil_measurements(depth_layer_id);

-- IoT / telemetría
CREATE INDEX IF NOT EXISTS ix_iot_observed_at          ON iot.iot_observations(observed_at);
CREATE INDEX IF NOT EXISTS ix_iot_deployment_time      ON iot.iot_observations(deployment_id, observed_at);
CREATE INDEX IF NOT EXISTS ix_iot_plant               ON iot.iot_observations(plant_id);
CREATE INDEX IF NOT EXISTS ix_telemetry_observation    ON iot.telemetry_packets(observation_id);
CREATE INDEX IF NOT EXISTS ix_telemetry_gateway        ON iot.telemetry_packets(gateway_id);

-- Calibración
CREATE INDEX IF NOT EXISTS ix_calibrations_device      ON calib.calibrations(device_id);
CREATE INDEX IF NOT EXISTS ix_maintenance_device       ON calib.maintenance_records(device_id);

-- Actividades
CREATE INDEX IF NOT EXISTS ix_field_events_plot        ON ops.field_events(plot_id);
CREATE INDEX IF NOT EXISTS ix_field_events_cycle       ON ops.field_events(crop_cycle_id);
CREATE INDEX IF NOT EXISTS ix_tasks_cycle              ON ops.agricultural_tasks(crop_cycle_id);
CREATE INDEX IF NOT EXISTS ix_tasks_status             ON ops.agricultural_tasks(status_id);

-- Finanzas
CREATE INDEX IF NOT EXISTS ix_tx_farm                  ON fin.financial_transactions(farm_id);
CREATE INDEX IF NOT EXISTS ix_tx_date                  ON fin.financial_transactions(transaction_date);
CREATE INDEX IF NOT EXISTS ix_alloc_tx                 ON fin.transaction_allocations(transaction_id);
CREATE INDEX IF NOT EXISTS ix_alloc_cycle              ON fin.transaction_allocations(crop_cycle_id);
CREATE INDEX IF NOT EXISTS ix_sales_farm               ON fin.sales(farm_id);
CREATE INDEX IF NOT EXISTS ix_sale_items_sale          ON fin.sale_items(sale_id);
CREATE INDEX IF NOT EXISTS ix_sale_items_harvest       ON fin.sale_items(harvest_id);

-- Inventario
CREATE INDEX IF NOT EXISTS ix_movements_warehouse      ON inv.inventory_movements(warehouse_id);
CREATE INDEX IF NOT EXISTS ix_movements_product        ON inv.inventory_movements(product_id);

-- IA (preguntas pendientes, conversación)
CREATE INDEX IF NOT EXISTS ix_messages_conversation    ON ai.messages(conversation_id);
CREATE INDEX IF NOT EXISTS ix_requests_status          ON ai.question_requests(status_id);
CREATE INDEX IF NOT EXISTS ix_runs_request             ON ai.ai_execution_runs(request_id);
CREATE INDEX IF NOT EXISTS ix_chunks_document          ON ai.knowledge_chunks(document_id);

-- Sincronización (estado e idempotencia)
CREATE INDEX IF NOT EXISTS ix_sync_ops_batch           ON sync.synchronization_operations(batch_id);
CREATE INDEX IF NOT EXISTS ix_sync_ops_status          ON sync.synchronization_operations(operation_status);

-- Auditoría / calidad
CREATE INDEX IF NOT EXISTS ix_audit_entity             ON dq.audit_logs(entity_type, entity_id);
CREATE INDEX IF NOT EXISTS ix_qc_results_observation   ON dq.quality_control_results(observation_id);

COMMIT;
