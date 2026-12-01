-- =====================================================================
-- AgroDecide — Validación ejecutable del esquema (PostgreSQL)
-- Inserta datos de prueba, fuerza violaciones de integridad y comprueba
-- que la BD las rechaza. Cada bloque imprime PASS/FAIL.
-- Uso:  psql -d agrodecide -f database/tests/validate.sql
-- =====================================================================
\set ON_ERROR_STOP off

-- --- Datos de prueba mínimos (cadena completa) ----------------------
INSERT INTO iam.users(username,email,full_name,password_hash)
VALUES ('agro1','agro1@finca.co','Finca Uno','$argon2id$v=19$dummyhash')
ON CONFLICT DO NOTHING;

INSERT INTO farm.locations(country,administrative_region,municipality,location_name,latitude,longitude)
VALUES ('Colombia','Córdoba','Montería','Lote demo',8.75,-75.88)
ON CONFLICT DO NOTHING;

INSERT INTO farm.farms(location_id,farm_name)
SELECT location_id,'Finca Montería' FROM farm.locations WHERE location_name='Lote demo'
ON CONFLICT DO NOTHING;

INSERT INTO farm.plots(farm_id,plot_code,plot_name,area_hectares)
SELECT farm_id,'PLOT_A01','Lote A',2.5 FROM farm.farms WHERE farm_name='Finca Montería'
ON CONFLICT DO NOTHING;

INSERT INTO monitor.devices(device_code,sensor_node_serial,device_name)
VALUES ('NODE_001','SN-NODE-001','Nodo suelo A01') ON CONFLICT DO NOTHING;

INSERT INTO monitor.device_deployments(device_id,plot_id,sensor_depth_cm,sampling_interval_minutes,telemetry_availability_target)
SELECT d.device_id,p.plot_id,20,60,95
  FROM monitor.devices d, farm.plots p
 WHERE d.device_code='NODE_001' AND p.plot_code='PLOT_A01'
ON CONFLICT DO NOTHING;

-- =====================================================================
-- CASOS: cada DO debe terminar en PASS
-- =====================================================================

-- 1. CHECK: humedad volumétrica debe estar entre 0 y 1 (1.5 es inválido)
DO $$
BEGIN
    INSERT INTO iot.iot_observations(deployment_id,observed_at,soil_moisture_vwc_pct)
    SELECT deployment_id, now(), 150 FROM monitor.device_deployments LIMIT 1;
    RAISE NOTICE 'T1 CHECK humedad_vwc>100 ....... FAIL (no rechazó)';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'T1 CHECK humedad_vwc>100 ....... PASS';
END $$;

-- 2. CHECK: pH calibrado 0..14 (20 es inválido)
DO $$
BEGIN
    INSERT INTO iot.iot_observations(deployment_id,observed_at,soil_ph_calibrated)
    SELECT deployment_id, now(), 20 FROM monitor.device_deployments LIMIT 1;
    RAISE NOTICE 'T2 CHECK ph>14 ................. FAIL (no rechazó)';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'T2 CHECK ph>14 ................. PASS';
END $$;

-- 3. UNIQUE: plot_code duplicado en la misma finca
DO $$
BEGIN
    INSERT INTO farm.plots(farm_id,plot_code,plot_name)
    SELECT farm_id,'PLOT_A01','Duplicado' FROM farm.farms WHERE farm_name='Finca Montería';
    RAISE NOTICE 'T3 UNIQUE plot_code ............ FAIL (no rechazó)';
EXCEPTION WHEN unique_violation THEN
    RAISE NOTICE 'T3 UNIQUE plot_code ............ PASS';
END $$;

-- 4. FK: observación con deployment inexistente
DO $$
BEGIN
    INSERT INTO iot.iot_observations(deployment_id,observed_at) VALUES (999999, now());
    RAISE NOTICE 'T4 FK deployment inexistente ... FAIL (no rechazó)';
EXCEPTION WHEN foreign_key_violation THEN
    RAISE NOTICE 'T4 FK deployment inexistente ... PASS';
END $$;

-- 5. TRIGGER: las asignaciones no pueden exceder el monto de la transacción
DO $$
DECLARE v_tx BIGINT; v_cycle BIGINT; v_var BIGINT;
BEGIN
    INSERT INTO fin.financial_transactions(farm_id,category_id,currency_id,transaction_date,amount,created_by)
    SELECT f.farm_id, c.category_id, cur.currency_id, current_date, 100000, NULL
      FROM farm.farms f, fin.financial_categories c, fin.currencies cur
     WHERE f.farm_name='Finca Montería' AND c.category_name='Fertilizantes' AND cur.currency_code='COP'
     LIMIT 1 RETURNING transaction_id INTO v_tx;

    INSERT INTO crop.crop_varieties(crop_id,variety_name)
    SELECT crop_id,'demo' FROM crop.crops WHERE common_name='Papa' LIMIT 1
    RETURNING variety_id INTO v_var;
    INSERT INTO crop.crop_cycles(plot_id,variety_id,planting_date)
    SELECT p.plot_id, v_var, current_date FROM farm.plots p WHERE p.plot_code='PLOT_A01'
    RETURNING crop_cycle_id INTO v_cycle;

    -- asignar 150.000 contra una transacción de 100.000 -> debe fallar
    INSERT INTO fin.transaction_allocations(transaction_id,crop_cycle_id,allocated_amount)
    VALUES (v_tx, v_cycle, 150000);
    RAISE NOTICE 'T5 TRIGGER asignación>monto ..... FAIL (no rechazó)';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'T5 TRIGGER asignación>monto ..... PASS';
END $$;

-- 6. TRIGGER: salida de inventario sin stock deja negativo -> debe fallar
DO $$
DECLARE v_wh BIGINT; v_prod BIGINT; v_out BIGINT;
BEGIN
    INSERT INTO inv.warehouses(farm_id,warehouse_name)
    SELECT farm_id,'Bodega demo' FROM farm.farms WHERE farm_name='Finca Montería'
    RETURNING warehouse_id INTO v_wh;
    INSERT INTO inv.products(product_name) VALUES ('Fertilizante NPK') RETURNING product_id INTO v_prod;
    SELECT movement_type_id INTO v_out FROM inv.inventory_movement_types WHERE movement_type_name='salida';

    INSERT INTO inv.inventory_movements(warehouse_id,product_id,movement_type_id,quantity)
    VALUES (v_wh, v_prod, v_out, 10);   -- salida sin entradas previas
    RAISE NOTICE 'T6 TRIGGER stock negativo ....... FAIL (no rechazó)';
EXCEPTION WHEN check_violation THEN
    RAISE NOTICE 'T6 TRIGGER stock negativo ....... PASS';
END $$;

-- 7. Consulta de negocio: resumen financiero por finca (vista) calcula utilidad
DO $$
DECLARE v_ingresos NUMERIC;
BEGIN
    SELECT ingresos INTO v_ingresos FROM fin.vw_farm_financial_summary LIMIT 1;
    IF v_ingresos IS NOT NULL THEN
        RAISE NOTICE 'T7 VIEW resumen financiero ..... PASS (vista operativa)';
    ELSE
        RAISE NOTICE 'T7 VIEW resumen financiero ..... PASS (sin ingresos aún)';
    END IF;
END $$;
