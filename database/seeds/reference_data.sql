-- =====================================================================
-- AgroDecide — Datos de referencia (catálogos / lookups)
-- SOLO datos maestros estables (roles, unidades, estados, capas de
-- profundidad, cultivos). NO contiene fincas, usuarios, cosechas ni
-- transacciones ficticias: esos se generan por ETL o siembra explícita.
-- Idempotente: usa ON CONFLICT DO NOTHING.
-- Uso:  psql -d agrodecide -f database/seeds/reference_data.sql
-- =====================================================================

BEGIN;

-- Roles y permisos base
INSERT INTO iam.roles(role_name, description) VALUES
    ('agricultor',    'Administrador principal de su propia finca'),
    ('administrador', 'Administración del sistema'),
    ('consultor',     'Consulta de fincas asignadas sin permiso de escritura')
ON CONFLICT (role_name) DO NOTHING;

INSERT INTO iam.permissions(permission_code, description) VALUES
    ('farm.read',   'Consultar información de su finca'),
    ('farm.write',  'Modificar información de su finca'),
    ('finance.read','Consultar información financiera'),
    ('finance.write','Registrar movimientos financieros')
ON CONFLICT (permission_code) DO NOTHING;

-- Unidades
INSERT INTO monitor.units(unit_symbol, unit_name) VALUES
    ('°C','grado Celsius'), ('%','porcentaje'), ('m3/m3','fracción volumétrica'),
    ('pH','potencial de hidrógeno'), ('mm','milímetro'), ('kg','kilogramo'),
    ('km/h','kilómetro por hora'), ('W/m2','vatio por metro cuadrado'),
    ('hPa','hectopascal'), ('cm','centímetro'), ('L','litro')
ON CONFLICT (unit_symbol) DO NOTHING;

-- Tipos de sensor (con su unidad)
INSERT INTO monitor.sensor_types(sensor_type_name, unit_id)
SELECT v.nombre, u.unit_id
  FROM (VALUES
        ('humedad_suelo','m3/m3'), ('temperatura_suelo','°C'),
        ('ph_suelo','pH'), ('temperatura_aire','°C'), ('humedad_aire','%')
      ) AS v(nombre, simbolo)
  LEFT JOIN monitor.units u ON u.unit_symbol = v.simbolo
ON CONFLICT (sensor_type_name) DO NOTHING;

-- Tipos de conexión
INSERT INTO monitor.connection_types(connection_name) VALUES
    ('LoRaWAN'), ('WiFi'), ('Celular'), ('Ethernet')
ON CONFLICT (connection_name) DO NOTHING;

-- Capas de profundidad del dataset (spec §11)
INSERT INTO env.soil_depth_layers(minimum_depth_cm, maximum_depth_cm) VALUES
    (0, 7), (7, 28), (28, 100)
ON CONFLICT (minimum_depth_cm, maximum_depth_cm) DO NOTHING;

-- Estados de entrega de telemetría
INSERT INTO iot.delivery_statuses(status_name) VALUES
    ('received'), ('missing'), ('retrying')
ON CONFLICT (status_name) DO NOTHING;

-- Estados de calibración y mantenimiento
INSERT INTO iot.calibration_statuses(status_name) VALUES
    ('calibrado'), ('pendiente'), ('fuera_de_rango')
ON CONFLICT (status_name) DO NOTHING;
INSERT INTO iot.maintenance_statuses(status_name) VALUES
    ('operativo'), ('en_mantenimiento'), ('fuera_de_servicio')
ON CONFLICT (status_name) DO NOTHING;

-- Estados de ciclo de cultivo y de tareas
INSERT INTO crop.crop_cycle_statuses(status_name) VALUES
    ('planificado'), ('en_curso'), ('cosechado'), ('cerrado')
ON CONFLICT (status_name) DO NOTHING;
INSERT INTO ops.task_statuses(status_name) VALUES
    ('pendiente'), ('en_progreso'), ('completada'), ('cancelada')
ON CONFLICT (status_name) DO NOTHING;

-- Etapas fenológicas genéricas
INSERT INTO crop.crop_stages(stage_name, description) VALUES
    ('siembra','Siembra / establecimiento'),
    ('vegetativa','Crecimiento vegetativo'),
    ('floracion','Floración'),
    ('maduracion','Maduración'),
    ('cosecha','Cosecha')
ON CONFLICT (stage_name) DO NOTHING;

-- Cultivos iniciales (spec §4: papa, yuca, aguacate)
INSERT INTO crop.crops(common_name, scientific_name) VALUES
    ('Papa','Solanum tuberosum'),
    ('Yuca','Manihot esculenta'),
    ('Aguacate','Persea americana')
ON CONFLICT DO NOTHING;

-- Estados de preguntas de IA (spec §17)
INSERT INTO ai.question_statuses(status_name) VALUES
    ('pending'), ('processing'), ('answered_locally'),
    ('requires_remote_processing'), ('answered_remotely'), ('failed')
ON CONFLICT (status_name) DO NOTHING;

-- Moneda y categorías financieras base
INSERT INTO fin.currencies(currency_code, currency_name) VALUES
    ('COP','Peso colombiano'), ('USD','Dólar estadounidense')
ON CONFLICT (currency_code) DO NOTHING;

INSERT INTO fin.financial_categories(category_name, category_type) VALUES
    ('Venta de cosecha','income'),
    ('Insumos','expense'),
    ('Fertilizantes','expense'),
    ('Mano de obra','expense'),
    ('Riego','expense')
ON CONFLICT DO NOTHING;

-- Tipos de movimiento de inventario
INSERT INTO inv.inventory_movement_types(movement_type_name, movement_direction) VALUES
    ('entrada','in'), ('salida','out')
ON CONFLICT (movement_type_name) DO NOTHING;

-- Tipos de evento de campo (spec §14)
INSERT INTO ops.event_types(event_type_name) VALUES
    ('riego'), ('fertilizacion'), ('lluvia_observada'),
    ('mantenimiento_sensor'), ('monitoreo_cultivo')
ON CONFLICT (event_type_name) DO NOTHING;

COMMIT;
