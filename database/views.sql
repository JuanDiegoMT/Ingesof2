-- =====================================================================
-- AgroDecide — Vistas SQL (PostgreSQL)
-- Valores derivados calculados por consulta/vista (spec §20), con manejo
-- de división por cero (NULLIF) y períodos incompletos.
-- Uso:  psql -d agrodecide -f database/views.sql
-- =====================================================================

BEGIN;

-- 1. Ambiente horario (clima + suelo por capa de profundidad)
CREATE OR REPLACE VIEW env.vw_hourly_environment AS
SELECT h.hourly_id, h.station_id, h.observed_at,
       h.temperature_2m_c, h.relative_humidity_2m_pct, h.precipitation_mm,
       h.et0_fao_evapotranspiration_mm,
       (COALESCE(h.precipitation_mm,0) - COALESCE(h.et0_fao_evapotranspiration_mm,0)) AS water_balance_mm,
       l.minimum_depth_cm, l.maximum_depth_cm,
       s.soil_temperature_c, s.soil_moisture_m3_m3
  FROM env.hourly_weather_observations h
  LEFT JOIN env.hourly_soil_measurements s ON s.hourly_id = h.hourly_id
  LEFT JOIN env.soil_depth_layers l        ON l.depth_layer_id = s.depth_layer_id;

-- 2. Ambiente diario
CREATE OR REPLACE VIEW env.vw_daily_environment AS
SELECT d.daily_id, d.station_id, d.observation_date,
       d.temperature_2m_mean_c, d.temperature_2m_max_c, d.temperature_2m_min_c,
       d.precipitation_sum_mm, d.et0_fao_evapotranspiration_mm,
       (COALESCE(d.precipitation_sum_mm,0) - COALESCE(d.et0_fao_evapotranspiration_mm,0)) AS water_balance_mm,
       l.minimum_depth_cm, l.maximum_depth_cm,
       ds.soil_temperature_mean_c, ds.soil_moisture_mean_m3_m3
  FROM env.daily_weather_observations d
  LEFT JOIN env.daily_soil_measurements ds ON ds.daily_id = d.daily_id
  LEFT JOIN env.soil_depth_layers l        ON l.depth_layer_id = ds.depth_layer_id;

-- 3. Observaciones IoT enriquecidas con despliegue/parcela/dispositivo
CREATE OR REPLACE VIEW iot.vw_iot_observations AS
SELECT o.observation_id, o.observed_at,
       dep.deployment_id, dep.plot_id, dev.device_code,
       o.soil_moisture_vwc_pct, o.soil_temperature_c, o.soil_ph_calibrated,
       o.plant_id
  FROM iot.iot_observations o
  JOIN monitor.device_deployments dep ON dep.deployment_id = o.deployment_id
  JOIN monitor.devices dev            ON dev.device_id = dep.device_id;

-- 4. Análisis de calibración (residual y error absoluto)
CREATE OR REPLACE VIEW calib.vw_calibration_analysis AS
SELECT c.calibration_id, c.calibration_code, c.device_id, c.sensor_id,
       c.reference_value, c.raw_reading, c.calibrated_value,
       (c.calibrated_value - c.reference_value)      AS calibration_residual,
       abs(c.calibrated_value - c.reference_value)   AS absolute_error,
       c.slope, c.intercept, c.calibration_date
  FROM calib.calibrations c;

-- 5. Eventos de campo
CREATE OR REPLACE VIEW ops.vw_field_events AS
SELECT e.event_id, e.event_code, e.plot_id, e.crop_cycle_id,
       et.event_type_name, e.start_datetime, e.end_datetime, e.amount, u.unit_symbol
  FROM ops.field_events e
  JOIN ops.event_types et ON et.event_type_id = e.event_type_id
  LEFT JOIN monitor.units u ON u.unit_id = et.unit_id;

-- 6. Resumen mensual (agregados de clima diario)
CREATE OR REPLACE VIEW env.vw_monthly_summary AS
SELECT station_id,
       date_trunc('month', observation_date)::date AS month,
       count(*)                       AS dias_con_datos,
       round(avg(temperature_2m_mean_c), 2) AS temp_media_c,
       sum(precipitation_sum_mm)      AS precipitacion_total_mm,
       sum(et0_fao_evapotranspiration_mm) AS et0_total_mm
  FROM env.daily_weather_observations
 GROUP BY station_id, date_trunc('month', observation_date);

-- 7. Disponibilidad de telemetría (recibidos / observaciones)
CREATE OR REPLACE VIEW iot.vw_telemetry_availability AS
SELECT dep.deployment_id,
       count(DISTINCT o.observation_id) AS observaciones,
       count(DISTINCT CASE WHEN ds.status_name = 'received' THEN tp.observation_id END) AS recibidas,
       round(100.0 * count(DISTINCT CASE WHEN ds.status_name = 'received' THEN tp.observation_id END)
             / NULLIF(count(DISTINCT o.observation_id), 0), 2) AS disponibilidad_pct
  FROM monitor.device_deployments dep
  LEFT JOIN iot.iot_observations o   ON o.deployment_id = dep.deployment_id
  LEFT JOIN iot.telemetry_packets tp ON tp.observation_id = o.observation_id
  LEFT JOIN iot.delivery_statuses ds ON ds.delivery_status_id = tp.delivery_status_id
 GROUP BY dep.deployment_id;

-- 8. Salud del dispositivo (última calibración y mantenimiento)
CREATE OR REPLACE VIEW monitor.vw_device_health AS
SELECT d.device_id, d.device_code,
       max(c.calibration_date)    AS ultima_calibracion,
       max(m.performed_at)        AS ultimo_mantenimiento,
       min(m.next_maintenance_at) FILTER (WHERE m.next_maintenance_at > now()) AS proximo_mantenimiento
  FROM monitor.devices d
  LEFT JOIN calib.calibrations c        ON c.device_id = d.device_id
  LEFT JOIN calib.maintenance_records m ON m.device_id = d.device_id
 GROUP BY d.device_id, d.device_code;

-- 9. Condiciones por parcela (última observación IoT)
CREATE OR REPLACE VIEW farm.vw_plot_conditions AS
SELECT DISTINCT ON (dep.plot_id)
       dep.plot_id, o.observed_at,
       o.soil_moisture_vwc_pct, o.soil_temperature_c, o.soil_ph_calibrated
  FROM iot.iot_observations o
  JOIN monitor.device_deployments dep ON dep.deployment_id = o.deployment_id
 ORDER BY dep.plot_id, o.observed_at DESC;

-- 10. Progreso del ciclo de cultivo (etapa actual)
CREATE OR REPLACE VIEW crop.vw_crop_cycle_progress AS
SELECT cc.crop_cycle_id, cc.plot_id, cc.variety_id,
       cc.planting_date, cc.expected_harvest_date, st.status_name,
       (SELECT cs.stage_name
          FROM crop.crop_stage_history h
          JOIN crop.crop_stages cs ON cs.crop_stage_id = h.crop_stage_id
         WHERE h.crop_cycle_id = cc.crop_cycle_id
         ORDER BY h.started_at DESC LIMIT 1) AS etapa_actual
  FROM crop.crop_cycles cc
  LEFT JOIN crop.crop_cycle_statuses st ON st.status_id = cc.status_id;

-- 11. Producción de cultivo (producción neta = bruta - rechazo)
CREATE OR REPLACE VIEW crop.vw_crop_production AS
SELECT cc.crop_cycle_id, cc.plot_id,
       sum(h.gross_weight_kg)                        AS produccion_bruta_kg,
       sum(h.rejected_weight_kg)                     AS rechazo_kg,
       sum(h.gross_weight_kg - h.rejected_weight_kg) AS produccion_neta_kg
  FROM crop.crop_cycles cc
  LEFT JOIN crop.harvests h ON h.crop_cycle_id = cc.crop_cycle_id
 GROUP BY cc.crop_cycle_id, cc.plot_id;

-- 12. Resumen financiero por finca (ingresos - egresos = utilidad)
CREATE OR REPLACE VIEW fin.vw_farm_financial_summary AS
SELECT t.farm_id,
       sum(CASE WHEN fc.category_type = 'income'  THEN t.amount ELSE 0 END) AS ingresos,
       sum(CASE WHEN fc.category_type = 'expense' THEN t.amount ELSE 0 END) AS egresos,
       sum(CASE WHEN fc.category_type = 'income'  THEN t.amount ELSE 0 END)
       - sum(CASE WHEN fc.category_type = 'expense' THEN t.amount ELSE 0 END) AS utilidad
  FROM fin.financial_transactions t
  JOIN fin.financial_categories fc ON fc.category_id = t.category_id
 GROUP BY t.farm_id;

-- 13. Rentabilidad por ciclo y moneda.
-- Nunca se suman importes expresados en monedas distintas. Las asignaciones
-- heredan la moneda de su transacción; los ingresos heredan la moneda de venta.
-- Se conservan las seis columnas originales y se agregan currency_id/currency_code.
CREATE OR REPLACE VIEW fin.vw_crop_profitability AS
WITH ventas AS (
    SELECT h.crop_cycle_id, s.currency_id,
           SUM(si.quantity_kg * si.unit_price) AS ingreso
      FROM fin.sale_items si
      JOIN fin.sales s ON s.sale_id = si.sale_id
      JOIN crop.harvests h ON h.harvest_id = si.harvest_id
      JOIN crop.crop_cycles cc ON cc.crop_cycle_id = h.crop_cycle_id
      JOIN farm.plots p ON p.plot_id = cc.plot_id AND p.farm_id = s.farm_id
     WHERE s.status <> 'cancelled'
     GROUP BY h.crop_cycle_id, s.currency_id
),
gastos AS (
    SELECT ta.crop_cycle_id, t.currency_id,
           SUM(ta.allocated_amount) AS asignado
      FROM fin.transaction_allocations ta
      JOIN fin.financial_transactions t ON t.transaction_id = ta.transaction_id
      JOIN fin.financial_categories fc ON fc.category_id = t.category_id
      JOIN crop.crop_cycles cc ON cc.crop_cycle_id = ta.crop_cycle_id
      JOIN farm.plots p ON p.plot_id = cc.plot_id AND p.farm_id = t.farm_id
     WHERE fc.category_type = 'expense'
     GROUP BY ta.crop_cycle_id, t.currency_id
),
ciclo_moneda AS (
    SELECT crop_cycle_id, currency_id FROM ventas
    UNION
    SELECT crop_cycle_id, currency_id FROM gastos
)
SELECT cc.crop_cycle_id,
       COALESCE(v.ingreso, 0) AS ingreso_ventas,
       COALESCE(g.asignado, 0) AS egreso_asignado,
       COALESCE(v.ingreso, 0) - COALESCE(g.asignado, 0) AS utilidad,
       prod.produccion_neta_kg,
       CASE WHEN g.asignado IS NULL THEN NULL
            ELSE round(g.asignado / NULLIF(prod.produccion_neta_kg, 0), 2)
       END AS costo_por_kg,
       cm.currency_id,
       cu.currency_code
  FROM crop.crop_cycles cc
  LEFT JOIN ciclo_moneda cm ON cm.crop_cycle_id = cc.crop_cycle_id
  LEFT JOIN ventas v ON v.crop_cycle_id = cc.crop_cycle_id
                    AND v.currency_id = cm.currency_id
  LEFT JOIN gastos g ON g.crop_cycle_id = cc.crop_cycle_id
                    AND g.currency_id = cm.currency_id
  LEFT JOIN fin.currencies cu ON cu.currency_id = cm.currency_id
  LEFT JOIN crop.vw_crop_production prod ON prod.crop_cycle_id = cc.crop_cycle_id;

-- 14. Stock de inventario (entradas - salidas)
CREATE OR REPLACE VIEW inv.vw_inventory_stock AS
SELECT m.warehouse_id, m.product_id,
       sum(CASE WHEN t.movement_direction = 'in'  THEN m.quantity
                WHEN t.movement_direction = 'out' THEN -m.quantity END) AS stock_disponible
  FROM inv.inventory_movements m
  JOIN inv.inventory_movement_types t ON t.movement_type_id = m.movement_type_id
 GROUP BY m.warehouse_id, m.product_id;

-- 15. Tareas agrícolas pendientes
CREATE OR REPLACE VIEW ops.vw_pending_agricultural_tasks AS
SELECT at.task_id, at.crop_cycle_id, at.description, at.scheduled_at, ts.status_name
  FROM ops.agricultural_tasks at
  LEFT JOIN ops.task_statuses ts ON ts.status_id = at.status_id
 WHERE at.completed_at IS NULL;

-- 16. Preguntas de IA pendientes
CREATE OR REPLACE VIEW ai.vw_pending_ai_questions AS
SELECT qr.request_id, qr.user_message_id, qs.status_name, qr.connectivity_mode, qr.created_at
  FROM ai.question_requests qr
  LEFT JOIN ai.question_statuses qs ON qs.status_id = qr.status_id
 WHERE qs.status_name IS NULL
    OR qs.status_name IN ('pending', 'processing', 'requires_remote_processing');

-- 17. Estado de sincronización
CREATE OR REPLACE VIEW sync.vw_synchronization_status AS
SELECT b.batch_id, b.client_device_id, b.synchronization_status,
       count(o.operation_id)                                        AS operaciones,
       count(o.operation_id) FILTER (WHERE o.operation_status = 'processed') AS procesadas,
       count(c.conflict_id)                                         AS conflictos
  FROM sync.synchronization_batches b
  LEFT JOIN sync.synchronization_operations o ON o.batch_id = b.batch_id
  LEFT JOIN sync.synchronization_conflicts c  ON c.operation_id = o.operation_id
 GROUP BY b.batch_id, b.client_device_id, b.synchronization_status;

COMMIT;
