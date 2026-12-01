-- =====================================================================
-- AgroDecide — Esquema relacional de producción (PostgreSQL 16)
-- Dataset base: IoT_Soil_Monitoring_Dataset_2025 (Montería, Córdoba, 2025)
-- 13 dominios lógicos implementados como esquemas SQL separados.
-- Convenciones: snake_case, PK por identidad (BIGINT), TIMESTAMPTZ en UTC,
-- NUMERIC para dinero y magnitudes científicas, 3NF salvo excepción
-- documentada. Todo el DDL corre en una sola transacción.
--   Uso:  psql -d agrodecide -f database/schema.sql
-- =====================================================================

BEGIN;

CREATE SCHEMA IF NOT EXISTS iam;      -- 1. Identidad y acceso
CREATE SCHEMA IF NOT EXISTS farm;     -- 2. Fincas y geografía
CREATE SCHEMA IF NOT EXISTS crop;     -- 3. Cultivos y producción
CREATE SCHEMA IF NOT EXISTS monitor;  -- 4. Infraestructura de monitoreo
CREATE SCHEMA IF NOT EXISTS env;      -- 5. Observaciones ambientales
CREATE SCHEMA IF NOT EXISTS iot;      -- 6. Mediciones IoT / telemetría
CREATE SCHEMA IF NOT EXISTS calib;    -- 7. Calibración y mantenimiento
CREATE SCHEMA IF NOT EXISTS ops;      -- 8. Actividades agrícolas
CREATE SCHEMA IF NOT EXISTS fin;      -- 9. Gestión financiera
CREATE SCHEMA IF NOT EXISTS inv;      -- 10. Inventario
CREATE SCHEMA IF NOT EXISTS ai;       -- 11. Interacciones de IA
CREATE SCHEMA IF NOT EXISTS sync;     -- 12. Sincronización offline
CREATE SCHEMA IF NOT EXISTS dq;       -- 13. Calidad de datos y auditoría

-- =====================================================================
-- 1. IDENTIDAD Y CONTROL DE ACCESO (iam)
-- =====================================================================

CREATE TABLE iam.users (
    user_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      TEXT NOT NULL UNIQUE,
    email         TEXT NOT NULL UNIQUE,
    full_name     TEXT NOT NULL,
    password_hash TEXT NOT NULL,                 -- Argon2id; nunca texto plano
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_login_at TIMESTAMPTZ,
    CONSTRAINT users_email_formato CHECK (email LIKE '%_@_%.__%')
);

CREATE TABLE iam.roles (
    role_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    role_name   TEXT NOT NULL UNIQUE,
    description TEXT
);

CREATE TABLE iam.user_roles (
    user_id BIGINT NOT NULL REFERENCES iam.users(user_id) ON DELETE CASCADE,
    role_id BIGINT NOT NULL REFERENCES iam.roles(role_id) ON DELETE RESTRICT,
    PRIMARY KEY (user_id, role_id)
);

CREATE TABLE iam.permissions (
    permission_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    permission_code TEXT NOT NULL UNIQUE,
    description     TEXT
);

CREATE TABLE iam.role_permissions (
    role_id       BIGINT NOT NULL REFERENCES iam.roles(role_id) ON DELETE CASCADE,
    permission_id BIGINT NOT NULL REFERENCES iam.permissions(permission_id) ON DELETE RESTRICT,
    PRIMARY KEY (role_id, permission_id)
);

CREATE TABLE iam.refresh_tokens (
    token_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES iam.users(user_id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL,                    -- hash del token; nunca el token en claro
    issued_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CONSTRAINT refresh_vigencia CHECK (expires_at > issued_at)
);

-- =====================================================================
-- 2. FINCAS Y GESTIÓN GEOGRÁFICA (farm)
-- =====================================================================

CREATE TABLE farm.locations (
    location_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    country               TEXT NOT NULL,
    administrative_region TEXT,
    municipality          TEXT,
    location_name         TEXT,
    latitude              NUMERIC(9,6) CHECK (latitude  BETWEEN -90  AND 90),
    longitude             NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
    timezone              TEXT NOT NULL DEFAULT 'America/Bogota'
);

CREATE TABLE farm.farms (
    farm_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_id BIGINT REFERENCES farm.locations(location_id) ON DELETE SET NULL,
    farm_name   TEXT NOT NULL,
    description TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE farm.farm_members (
    farm_id   BIGINT NOT NULL REFERENCES farm.farms(farm_id) ON DELETE CASCADE,
    user_id   BIGINT NOT NULL REFERENCES iam.users(user_id)  ON DELETE CASCADE,
    role_id   BIGINT REFERENCES iam.roles(role_id)           ON DELETE SET NULL,
    joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (farm_id, user_id)
);

CREATE TABLE farm.plots (
    plot_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id       BIGINT NOT NULL REFERENCES farm.farms(farm_id) ON DELETE CASCADE,
    plot_code     TEXT NOT NULL,
    plot_name     TEXT,
    area_hectares NUMERIC(10,4) CHECK (area_hectares > 0),
    latitude      NUMERIC(9,6) CHECK (latitude  BETWEEN -90  AND 90),
    longitude     NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
    is_active     BOOLEAN NOT NULL DEFAULT TRUE,
    CONSTRAINT plots_codigo_unico UNIQUE (farm_id, plot_code)
);

CREATE TABLE farm.plants (
    plant_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plot_id    BIGINT NOT NULL REFERENCES farm.plots(plot_id) ON DELETE CASCADE,
    plant_code TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT plants_codigo_unico UNIQUE (plot_id, plant_code)
);

CREATE TABLE farm.soil_types (
    soil_type_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    soil_type_name TEXT NOT NULL UNIQUE,
    description    TEXT
);

CREATE TABLE farm.plot_soil_profiles (
    soil_profile_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plot_id            BIGINT NOT NULL REFERENCES farm.plots(plot_id)  ON DELETE CASCADE,
    soil_type_id       BIGINT REFERENCES farm.soil_types(soil_type_id) ON DELETE SET NULL,
    sampled_at         TIMESTAMPTZ,
    organic_matter_pct NUMERIC(5,2) CHECK (organic_matter_pct BETWEEN 0 AND 100),
    sand_pct           NUMERIC(5,2) CHECK (sand_pct BETWEEN 0 AND 100),
    silt_pct           NUMERIC(5,2) CHECK (silt_pct BETWEEN 0 AND 100),
    clay_pct           NUMERIC(5,2) CHECK (clay_pct BETWEEN 0 AND 100)
);

-- =====================================================================
-- 3. CULTIVOS Y PRODUCCIÓN AGRÍCOLA (crop)
-- =====================================================================

CREATE TABLE crop.crops (
    crop_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    common_name     TEXT NOT NULL,
    scientific_name TEXT,
    description     TEXT
);

CREATE TABLE crop.crop_varieties (
    variety_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    crop_id      BIGINT NOT NULL REFERENCES crop.crops(crop_id) ON DELETE CASCADE,
    variety_name TEXT NOT NULL,
    description  TEXT,
    CONSTRAINT variedad_unica UNIQUE (crop_id, variety_name)
);

CREATE TABLE crop.crop_stages (
    crop_stage_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    stage_name    TEXT NOT NULL UNIQUE,
    description   TEXT
);

CREATE TABLE crop.crop_cycle_statuses (
    status_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name TEXT NOT NULL UNIQUE
);

CREATE TABLE crop.crop_cycles (
    crop_cycle_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    plot_id               BIGINT NOT NULL REFERENCES farm.plots(plot_id)             ON DELETE RESTRICT,
    variety_id            BIGINT NOT NULL REFERENCES crop.crop_varieties(variety_id) ON DELETE RESTRICT,
    planting_date         DATE NOT NULL,
    expected_harvest_date DATE,
    actual_end_date       DATE,
    planted_area_hectares NUMERIC(10,4) CHECK (planted_area_hectares > 0),
    initial_plant_count   INTEGER CHECK (initial_plant_count >= 0),
    expected_yield_kg     NUMERIC(12,3) CHECK (expected_yield_kg >= 0),
    status_id             BIGINT REFERENCES crop.crop_cycle_statuses(status_id) ON DELETE SET NULL,
    CONSTRAINT ciclo_fechas CHECK (expected_harvest_date IS NULL OR expected_harvest_date >= planting_date),
    CONSTRAINT ciclo_fin    CHECK (actual_end_date       IS NULL OR actual_end_date       >= planting_date)
);

CREATE TABLE crop.crop_stage_history (
    stage_history_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    crop_cycle_id    BIGINT NOT NULL REFERENCES crop.crop_cycles(crop_cycle_id) ON DELETE CASCADE,
    crop_stage_id    BIGINT NOT NULL REFERENCES crop.crop_stages(crop_stage_id) ON DELETE RESTRICT,
    started_at       TIMESTAMPTZ NOT NULL,
    ended_at         TIMESTAMPTZ,
    CONSTRAINT etapa_rango CHECK (ended_at IS NULL OR ended_at >= started_at)
);

CREATE TABLE crop.harvests (
    harvest_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    crop_cycle_id      BIGINT NOT NULL REFERENCES crop.crop_cycles(crop_cycle_id) ON DELETE RESTRICT,
    harvest_date       DATE NOT NULL,
    gross_weight_kg    NUMERIC(12,3) NOT NULL CHECK (gross_weight_kg >= 0),
    rejected_weight_kg NUMERIC(12,3) NOT NULL DEFAULT 0 CHECK (rejected_weight_kg >= 0),
    notes              TEXT,
    CONSTRAINT rechazo_no_excede CHECK (rejected_weight_kg <= gross_weight_kg)
);

CREATE TABLE crop.crop_requirements (
    requirement_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variety_id                BIGINT NOT NULL REFERENCES crop.crop_varieties(variety_id) ON DELETE CASCADE,
    crop_stage_id             BIGINT NOT NULL REFERENCES crop.crop_stages(crop_stage_id) ON DELETE RESTRICT,
    minimum_temperature_c     NUMERIC(5,2),
    maximum_temperature_c     NUMERIC(5,2),
    minimum_soil_moisture_pct NUMERIC(5,2) CHECK (minimum_soil_moisture_pct BETWEEN 0 AND 100),
    maximum_soil_moisture_pct NUMERIC(5,2) CHECK (maximum_soil_moisture_pct BETWEEN 0 AND 100),
    minimum_ph                NUMERIC(4,2) CHECK (minimum_ph BETWEEN 0 AND 14),
    maximum_ph                NUMERIC(4,2) CHECK (maximum_ph BETWEEN 0 AND 14),
    water_requirement_mm      NUMERIC(8,2) CHECK (water_requirement_mm >= 0),
    source_reference          TEXT,
    CONSTRAINT req_temp CHECK (maximum_temperature_c IS NULL OR minimum_temperature_c IS NULL OR maximum_temperature_c >= minimum_temperature_c),
    CONSTRAINT req_hum  CHECK (maximum_soil_moisture_pct IS NULL OR minimum_soil_moisture_pct IS NULL OR maximum_soil_moisture_pct >= minimum_soil_moisture_pct),
    CONSTRAINT req_ph   CHECK (maximum_ph IS NULL OR minimum_ph IS NULL OR maximum_ph >= minimum_ph)
);

-- =====================================================================
-- 4. INFRAESTRUCTURA DE MONITOREO (monitor)
-- =====================================================================

CREATE TABLE monitor.monitoring_stations (
    station_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    location_id         BIGINT REFERENCES farm.locations(location_id) ON DELETE SET NULL,
    station_code        TEXT NOT NULL UNIQUE,
    hydroclimatic_source TEXT,
    data_source_note    TEXT
);

CREATE TABLE monitor.station_plot_assignments (
    assignment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_id    BIGINT NOT NULL REFERENCES monitor.monitoring_stations(station_id) ON DELETE CASCADE,
    plot_id       BIGINT NOT NULL REFERENCES farm.plots(plot_id)                     ON DELETE CASCADE,
    valid_from    DATE,
    valid_until   DATE,
    CONSTRAINT asignacion_rango CHECK (valid_until IS NULL OR valid_from IS NULL OR valid_until >= valid_from)
);

CREATE TABLE monitor.devices (
    device_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_code        TEXT NOT NULL UNIQUE,
    sensor_node_serial TEXT UNIQUE,
    device_name        TEXT,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE monitor.connection_types (
    connection_type_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    connection_name    TEXT NOT NULL UNIQUE
);

CREATE TABLE monitor.gateways (
    gateway_id         BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    gateway_code       TEXT NOT NULL UNIQUE,
    connection_type_id BIGINT REFERENCES monitor.connection_types(connection_type_id) ON DELETE SET NULL
);

CREATE TABLE monitor.firmware_versions (
    firmware_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    firmware_version TEXT NOT NULL UNIQUE
);

CREATE TABLE monitor.units (
    unit_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    unit_symbol TEXT NOT NULL UNIQUE,
    unit_name   TEXT
);

CREATE TABLE monitor.sensor_types (
    sensor_type_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sensor_type_name TEXT NOT NULL UNIQUE,
    unit_id          BIGINT REFERENCES monitor.units(unit_id) ON DELETE SET NULL
);

CREATE TABLE monitor.hardware_components (
    component_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    component_name     TEXT NOT NULL,
    component_category TEXT
);

CREATE TABLE monitor.station_components (
    station_id   BIGINT NOT NULL REFERENCES monitor.monitoring_stations(station_id) ON DELETE CASCADE,
    component_id BIGINT NOT NULL REFERENCES monitor.hardware_components(component_id) ON DELETE RESTRICT,
    PRIMARY KEY (station_id, component_id)
);

CREATE TABLE monitor.device_components (
    device_id    BIGINT NOT NULL REFERENCES monitor.devices(device_id)            ON DELETE CASCADE,
    component_id BIGINT NOT NULL REFERENCES monitor.hardware_components(component_id) ON DELETE RESTRICT,
    PRIMARY KEY (device_id, component_id)
);

CREATE TABLE monitor.sensors (
    sensor_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id      BIGINT NOT NULL REFERENCES monitor.devices(device_id)              ON DELETE CASCADE,
    sensor_type_id BIGINT NOT NULL REFERENCES monitor.sensor_types(sensor_type_id)    ON DELETE RESTRICT,
    component_id   BIGINT REFERENCES monitor.hardware_components(component_id)         ON DELETE SET NULL,
    sensor_serial  TEXT,
    installed_at   TIMESTAMPTZ,
    removed_at     TIMESTAMPTZ,
    CONSTRAINT sensor_rango CHECK (removed_at IS NULL OR installed_at IS NULL OR removed_at >= installed_at)
);

CREATE TABLE monitor.monitoring_periods (
    period_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_id BIGINT NOT NULL REFERENCES monitor.monitoring_stations(station_id) ON DELETE CASCADE,
    start_date DATE NOT NULL,
    end_date   DATE,
    CONSTRAINT periodo_rango CHECK (end_date IS NULL OR end_date >= start_date)
);

-- lookups de estado usados por despliegues e IoT (definidos antes de device_deployments/iot)
CREATE TABLE iot.calibration_statuses (
    calibration_status_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name           TEXT NOT NULL UNIQUE
);

CREATE TABLE iot.maintenance_statuses (
    maintenance_status_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name           TEXT NOT NULL UNIQUE
);

CREATE TABLE monitor.device_deployments (
    deployment_id                BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id                    BIGINT NOT NULL REFERENCES monitor.devices(device_id)              ON DELETE RESTRICT,
    plot_id                      BIGINT NOT NULL REFERENCES farm.plots(plot_id)                     ON DELETE RESTRICT,
    period_id                    BIGINT REFERENCES monitor.monitoring_periods(period_id)            ON DELETE SET NULL,
    connection_type_id           BIGINT REFERENCES monitor.connection_types(connection_type_id)     ON DELETE SET NULL,
    sensor_depth_cm              NUMERIC(6,2) CHECK (sensor_depth_cm >= 0),
    sampling_interval_minutes    INTEGER CHECK (sampling_interval_minutes > 0),
    latency_target_seconds       INTEGER CHECK (latency_target_seconds >= 0),
    telemetry_availability_target NUMERIC(5,2) CHECK (telemetry_availability_target BETWEEN 0 AND 100),
    deployed_at                  TIMESTAMPTZ,
    removed_at                   TIMESTAMPTZ,
    CONSTRAINT deployment_rango CHECK (removed_at IS NULL OR deployed_at IS NULL OR removed_at >= deployed_at)
);

-- =====================================================================
-- 5. OBSERVACIONES AMBIENTALES (env)
-- =====================================================================

CREATE TABLE env.hourly_weather_observations (
    hourly_id                      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_id                     BIGINT NOT NULL REFERENCES monitor.monitoring_stations(station_id) ON DELETE CASCADE,
    observed_at                    TIMESTAMPTZ NOT NULL,
    temperature_2m_c               NUMERIC(6,2),
    relative_humidity_2m_pct       NUMERIC(5,2) CHECK (relative_humidity_2m_pct BETWEEN 0 AND 100),
    dew_point_2m_c                 NUMERIC(6,2),
    precipitation_mm               NUMERIC(8,3) CHECK (precipitation_mm >= 0),
    rain_mm                        NUMERIC(8,3) CHECK (rain_mm >= 0),
    et0_fao_evapotranspiration_mm  NUMERIC(8,3),
    vapour_pressure_deficit_kpa    NUMERIC(8,3),
    wind_speed_10m_kmh             NUMERIC(7,2) CHECK (wind_speed_10m_kmh >= 0),
    shortwave_radiation_w_m2       NUMERIC(9,2),
    day_night_proxy                TEXT,
    CONSTRAINT hourly_weather_unico UNIQUE (station_id, observed_at)
);

CREATE TABLE env.daily_weather_observations (
    daily_id                       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    station_id                     BIGINT NOT NULL REFERENCES monitor.monitoring_stations(station_id) ON DELETE CASCADE,
    observation_date               DATE NOT NULL,
    temperature_2m_mean_c          NUMERIC(6,2),
    temperature_2m_max_c           NUMERIC(6,2),
    temperature_2m_min_c           NUMERIC(6,2),
    relative_humidity_2m_mean_pct  NUMERIC(5,2) CHECK (relative_humidity_2m_mean_pct BETWEEN 0 AND 100),
    dew_point_2m_mean_c            NUMERIC(6,2),
    precipitation_sum_mm           NUMERIC(8,3) CHECK (precipitation_sum_mm >= 0),
    rain_sum_mm                    NUMERIC(8,3) CHECK (rain_sum_mm >= 0),
    precipitation_hours_h          NUMERIC(5,2) CHECK (precipitation_hours_h BETWEEN 0 AND 24),
    shortwave_radiation_sum_mj_m2  NUMERIC(9,3),
    et0_fao_evapotranspiration_mm  NUMERIC(8,3),
    wind_speed_10m_mean_kmh        NUMERIC(7,2) CHECK (wind_speed_10m_mean_kmh >= 0),
    wind_speed_10m_max_kmh         NUMERIC(7,2) CHECK (wind_speed_10m_max_kmh >= 0),
    wind_gusts_10m_max_kmh         NUMERIC(7,2) CHECK (wind_gusts_10m_max_kmh >= 0),
    surface_pressure_mean_hpa      NUMERIC(8,2),
    CONSTRAINT daily_weather_unico UNIQUE (station_id, observation_date),
    CONSTRAINT daily_temp_rango CHECK (temperature_2m_max_c IS NULL OR temperature_2m_min_c IS NULL OR temperature_2m_max_c >= temperature_2m_min_c)
);

CREATE TABLE env.soil_depth_layers (
    depth_layer_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    minimum_depth_cm NUMERIC(6,2) NOT NULL CHECK (minimum_depth_cm >= 0),
    maximum_depth_cm NUMERIC(6,2) NOT NULL CHECK (maximum_depth_cm >= 0),
    CONSTRAINT capa_rango CHECK (maximum_depth_cm > minimum_depth_cm),
    CONSTRAINT capa_unica UNIQUE (minimum_depth_cm, maximum_depth_cm)
);

CREATE TABLE env.hourly_soil_measurements (
    hourly_soil_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    hourly_id          BIGINT NOT NULL REFERENCES env.hourly_weather_observations(hourly_id) ON DELETE CASCADE,
    depth_layer_id     BIGINT NOT NULL REFERENCES env.soil_depth_layers(depth_layer_id)      ON DELETE RESTRICT,
    soil_temperature_c NUMERIC(6,2),
    soil_moisture_m3_m3 NUMERIC(5,4) CHECK (soil_moisture_m3_m3 BETWEEN 0 AND 1),
    CONSTRAINT hourly_soil_unico UNIQUE (hourly_id, depth_layer_id)
);

CREATE TABLE env.daily_soil_measurements (
    daily_soil_id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    daily_id                BIGINT NOT NULL REFERENCES env.daily_weather_observations(daily_id) ON DELETE CASCADE,
    depth_layer_id          BIGINT NOT NULL REFERENCES env.soil_depth_layers(depth_layer_id)    ON DELETE RESTRICT,
    soil_temperature_mean_c NUMERIC(6,2),
    soil_moisture_mean_m3_m3 NUMERIC(5,4) CHECK (soil_moisture_mean_m3_m3 BETWEEN 0 AND 1),
    CONSTRAINT daily_soil_unico UNIQUE (daily_id, depth_layer_id)
);

-- =====================================================================
-- 6. MEDICIONES IoT Y TELEMETRÍA (iot)
-- =====================================================================

CREATE TABLE iot.iot_observations (
    observation_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    deployment_id         BIGINT NOT NULL REFERENCES monitor.device_deployments(deployment_id) ON DELETE RESTRICT,
    plant_id              BIGINT REFERENCES farm.plants(plant_id)                     ON DELETE SET NULL,
    firmware_id           BIGINT REFERENCES monitor.firmware_versions(firmware_id)    ON DELETE SET NULL,
    calibration_status_id BIGINT REFERENCES iot.calibration_statuses(calibration_status_id) ON DELETE SET NULL,
    maintenance_status_id BIGINT REFERENCES iot.maintenance_statuses(maintenance_status_id) ON DELETE SET NULL,
    observed_at           TIMESTAMPTZ NOT NULL,
    latitude              NUMERIC(9,6) CHECK (latitude  BETWEEN -90  AND 90),
    longitude             NUMERIC(9,6) CHECK (longitude BETWEEN -180 AND 180),
    soil_moisture_raw     NUMERIC(12,4),
    soil_moisture_vwc_pct NUMERIC(5,2) CHECK (soil_moisture_vwc_pct BETWEEN 0 AND 100),
    soil_temperature_c    NUMERIC(6,2),
    soil_ph_raw           NUMERIC(12,4),
    soil_ph_calibrated    NUMERIC(4,2) CHECK (soil_ph_calibrated BETWEEN 0 AND 14),
    -- Soporta múltiples sensores/plantas por instante vía (deployment, plant, observed_at)
    CONSTRAINT iot_observacion_unica UNIQUE (deployment_id, plant_id, observed_at)
);

CREATE TABLE iot.power_measurements (
    observation_id          BIGINT PRIMARY KEY REFERENCES iot.iot_observations(observation_id) ON DELETE CASCADE,
    battery_voltage_v       NUMERIC(6,3) CHECK (battery_voltage_v >= 0),
    current_sleep_ma        NUMERIC(10,4),
    current_measurement_ma  NUMERIC(10,4),
    current_transmission_ma NUMERIC(10,4)
);

CREATE TABLE iot.delivery_statuses (
    delivery_status_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name        TEXT NOT NULL UNIQUE
);

CREATE TABLE iot.telemetry_packets (
    telemetry_id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    observation_id             BIGINT NOT NULL REFERENCES iot.iot_observations(observation_id) ON DELETE CASCADE,
    gateway_id                 BIGINT REFERENCES monitor.gateways(gateway_id)                  ON DELETE SET NULL,
    delivery_status_id         BIGINT REFERENCES iot.delivery_statuses(delivery_status_id)     ON DELETE SET NULL,
    packet_id_sent             TEXT,
    packet_id_received         TEXT,
    node_timestamp             TIMESTAMPTZ,
    platform_received_timestamp TIMESTAMPTZ,
    payload_size_bytes         INTEGER CHECK (payload_size_bytes >= 0),
    rssi_dbm                   NUMERIC(6,2),
    snr_db                     NUMERIC(6,2)
    -- Soporta múltiples intentos de transmisión por observación (sin UNIQUE sobre observation_id).
);

-- =====================================================================
-- 7. CALIBRACIÓN Y MANTENIMIENTO (calib)
-- =====================================================================

CREATE TABLE calib.operators (
    operator_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id       BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL,
    operator_code TEXT NOT NULL UNIQUE
);

CREATE TABLE calib.calibration_methods (
    method_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sensor_type_id BIGINT REFERENCES monitor.sensor_types(sensor_type_id) ON DELETE SET NULL,
    method_name    TEXT NOT NULL
);

CREATE TABLE calib.calibrations (
    calibration_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    calibration_code      TEXT NOT NULL UNIQUE,
    device_id             BIGINT NOT NULL REFERENCES monitor.devices(device_id)            ON DELETE RESTRICT,
    sensor_id             BIGINT REFERENCES monitor.sensors(sensor_id)                     ON DELETE SET NULL,
    method_id             BIGINT REFERENCES calib.calibration_methods(method_id)           ON DELETE SET NULL,
    operator_id           BIGINT REFERENCES calib.operators(operator_id)                   ON DELETE SET NULL,
    calibration_status_id BIGINT REFERENCES iot.calibration_statuses(calibration_status_id) ON DELETE SET NULL,
    calibration_date      TIMESTAMPTZ,
    reference_value       NUMERIC(12,4),
    raw_reading           NUMERIC(12,4),
    calibrated_value      NUMERIC(12,4),
    slope                 NUMERIC(12,6),
    intercept             NUMERIC(12,6),
    temperature_compensation_applied BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE calib.maintenance_records (
    maintenance_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    device_id             BIGINT NOT NULL REFERENCES monitor.devices(device_id)           ON DELETE RESTRICT,
    operator_id           BIGINT REFERENCES calib.operators(operator_id)                  ON DELETE SET NULL,
    maintenance_status_id BIGINT REFERENCES iot.maintenance_statuses(maintenance_status_id) ON DELETE SET NULL,
    performed_at          TIMESTAMPTZ,
    description           TEXT,
    next_maintenance_at   TIMESTAMPTZ
);

-- =====================================================================
-- 8. ACTIVIDADES AGRÍCOLAS (ops)
-- =====================================================================

CREATE TABLE ops.event_types (
    event_type_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type_name TEXT NOT NULL UNIQUE,
    unit_id         BIGINT REFERENCES monitor.units(unit_id) ON DELETE SET NULL
);

CREATE TABLE ops.field_events (
    event_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_code     TEXT NOT NULL UNIQUE,
    plot_id        BIGINT NOT NULL REFERENCES farm.plots(plot_id)              ON DELETE RESTRICT,
    crop_cycle_id  BIGINT REFERENCES crop.crop_cycles(crop_cycle_id)           ON DELETE SET NULL,
    event_type_id  BIGINT NOT NULL REFERENCES ops.event_types(event_type_id)   ON DELETE RESTRICT,
    crop_stage_id  BIGINT REFERENCES crop.crop_stages(crop_stage_id)           ON DELETE SET NULL,
    operator_id    BIGINT REFERENCES calib.operators(operator_id)              ON DELETE SET NULL,
    start_datetime TIMESTAMPTZ,
    end_datetime   TIMESTAMPTZ,
    amount         NUMERIC(14,4),
    notes          TEXT,
    CONSTRAINT evento_rango CHECK (end_datetime IS NULL OR start_datetime IS NULL OR end_datetime >= start_datetime)
);

CREATE TABLE ops.task_statuses (
    status_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name TEXT NOT NULL UNIQUE
);

CREATE TABLE ops.agricultural_tasks (
    task_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    crop_cycle_id    BIGINT NOT NULL REFERENCES crop.crop_cycles(crop_cycle_id) ON DELETE CASCADE,
    event_type_id    BIGINT REFERENCES ops.event_types(event_type_id)           ON DELETE SET NULL,
    assigned_user_id BIGINT REFERENCES iam.users(user_id)                       ON DELETE SET NULL,
    description      TEXT,
    scheduled_at     TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    status_id        BIGINT REFERENCES ops.task_statuses(status_id)             ON DELETE SET NULL
);

-- =====================================================================
-- 9. GESTIÓN FINANCIERA (fin)
-- =====================================================================

CREATE TABLE fin.currencies (
    currency_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    currency_code TEXT NOT NULL UNIQUE,
    currency_name TEXT
);

CREATE TABLE fin.financial_categories (
    category_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name TEXT NOT NULL,
    category_type TEXT NOT NULL CHECK (category_type IN ('income', 'expense'))
);

CREATE TABLE fin.financial_transactions (
    transaction_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id          BIGINT NOT NULL REFERENCES farm.farms(farm_id)                   ON DELETE RESTRICT,
    category_id      BIGINT NOT NULL REFERENCES fin.financial_categories(category_id)  ON DELETE RESTRICT,
    currency_id      BIGINT NOT NULL REFERENCES fin.currencies(currency_id)           ON DELETE RESTRICT,
    transaction_date DATE NOT NULL,
    amount           NUMERIC(16,2) NOT NULL CHECK (amount > 0),
    description      TEXT,
    reference_number TEXT,
    created_by       BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL,
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE fin.transaction_allocations (
    allocation_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    transaction_id   BIGINT NOT NULL REFERENCES fin.financial_transactions(transaction_id) ON DELETE CASCADE,
    crop_cycle_id    BIGINT NOT NULL REFERENCES crop.crop_cycles(crop_cycle_id)            ON DELETE RESTRICT,
    allocated_amount NUMERIC(16,2) NOT NULL CHECK (allocated_amount > 0)
    -- Regla "suma de asignaciones <= monto" se valida en servicio/trigger (ver constraints.sql).
);

CREATE TABLE fin.suppliers (
    supplier_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id            BIGINT NOT NULL REFERENCES farm.farms(farm_id) ON DELETE CASCADE,
    supplier_name      TEXT NOT NULL,
    contact_information TEXT
);

CREATE TABLE fin.customers (
    customer_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id            BIGINT NOT NULL REFERENCES farm.farms(farm_id) ON DELETE CASCADE,
    customer_name      TEXT NOT NULL,
    contact_information TEXT
);

CREATE TABLE fin.sales (
    sale_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id     BIGINT NOT NULL REFERENCES farm.farms(farm_id)         ON DELETE RESTRICT,
    customer_id BIGINT REFERENCES fin.customers(customer_id)           ON DELETE SET NULL,
    currency_id BIGINT NOT NULL REFERENCES fin.currencies(currency_id) ON DELETE RESTRICT,
    sale_date   DATE NOT NULL,
    status      TEXT NOT NULL DEFAULT 'registered'
);

CREATE TABLE fin.sale_items (
    sale_item_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sale_id      BIGINT NOT NULL REFERENCES fin.sales(sale_id)        ON DELETE CASCADE,
    harvest_id   BIGINT REFERENCES crop.harvests(harvest_id)          ON DELETE RESTRICT,
    quantity_kg  NUMERIC(12,3) NOT NULL CHECK (quantity_kg > 0),
    unit_price   NUMERIC(16,2) NOT NULL CHECK (unit_price >= 0)
    -- Total de venta se calcula desde los ítems (quantity_kg * unit_price).
);

-- =====================================================================
-- 10. INVENTARIO (inv)
-- =====================================================================

CREATE TABLE inv.product_categories (
    product_category_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    category_name       TEXT NOT NULL UNIQUE
);

CREATE TABLE inv.products (
    product_id          BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    product_category_id BIGINT REFERENCES inv.product_categories(product_category_id) ON DELETE SET NULL,
    unit_id             BIGINT REFERENCES monitor.units(unit_id)                      ON DELETE SET NULL,
    product_name        TEXT NOT NULL,
    description         TEXT
);

CREATE TABLE inv.warehouses (
    warehouse_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    farm_id        BIGINT NOT NULL REFERENCES farm.farms(farm_id) ON DELETE CASCADE,
    warehouse_name TEXT NOT NULL
);

CREATE TABLE inv.inventory_movement_types (
    movement_type_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    movement_type_name TEXT NOT NULL UNIQUE,
    movement_direction TEXT NOT NULL CHECK (movement_direction IN ('in', 'out'))
);

CREATE TABLE inv.inventory_movements (
    movement_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    warehouse_id   BIGINT NOT NULL REFERENCES inv.warehouses(warehouse_id)             ON DELETE RESTRICT,
    product_id     BIGINT NOT NULL REFERENCES inv.products(product_id)                 ON DELETE RESTRICT,
    movement_type_id BIGINT NOT NULL REFERENCES inv.inventory_movement_types(movement_type_id) ON DELETE RESTRICT,
    field_event_id BIGINT REFERENCES ops.field_events(event_id)                        ON DELETE SET NULL,
    quantity       NUMERIC(14,4) NOT NULL CHECK (quantity > 0),
    unit_cost      NUMERIC(16,2) CHECK (unit_cost >= 0),
    occurred_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by     BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL
    -- Stock disponible se calcula desde los movimientos (entradas - salidas).
);

-- =====================================================================
-- 11. INTERACCIONES DE IA (ai)
-- =====================================================================

CREATE TABLE ai.conversations (
    conversation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id         BIGINT NOT NULL REFERENCES iam.users(user_id) ON DELETE CASCADE,
    title           TEXT,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai.messages (
    message_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    conversation_id BIGINT NOT NULL REFERENCES ai.conversations(conversation_id) ON DELETE CASCADE,
    message_role    TEXT NOT NULL CHECK (message_role IN ('user', 'assistant', 'system', 'tool')),
    message_content TEXT NOT NULL,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai.ai_models (
    model_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    model_name     TEXT NOT NULL,
    model_version  TEXT,
    execution_type TEXT NOT NULL CHECK (execution_type IN ('local_device', 'remote_server', 'external_provider')),
    provider       TEXT
);

CREATE TABLE ai.question_statuses (
    status_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    status_name TEXT NOT NULL UNIQUE
);

CREATE TABLE ai.question_requests (
    request_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_message_id  BIGINT NOT NULL REFERENCES ai.messages(message_id)         ON DELETE CASCADE,
    status_id        BIGINT REFERENCES ai.question_statuses(status_id)          ON DELETE SET NULL,
    connectivity_mode TEXT CHECK (connectivity_mode IN ('online', 'offline')),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at     TIMESTAMPTZ
);

CREATE TABLE ai.ai_execution_runs (
    execution_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id       BIGINT NOT NULL REFERENCES ai.question_requests(request_id) ON DELETE CASCADE,
    model_id         BIGINT REFERENCES ai.ai_models(model_id)                    ON DELETE SET NULL,
    started_at       TIMESTAMPTZ,
    completed_at     TIMESTAMPTZ,
    confidence_score NUMERIC(5,4) CHECK (confidence_score BETWEEN 0 AND 1),
    execution_status TEXT,
    error_message    TEXT
);

CREATE TABLE ai.knowledge_sources (
    source_id        BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_name      TEXT NOT NULL,
    source_url       TEXT,
    publisher        TEXT,
    publication_date DATE,
    retrieved_at     TIMESTAMPTZ
);

CREATE TABLE ai.knowledge_documents (
    document_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_id        BIGINT REFERENCES ai.knowledge_sources(source_id) ON DELETE SET NULL,
    document_title   TEXT NOT NULL,
    content_hash     TEXT,
    document_version TEXT
);

CREATE TABLE ai.knowledge_chunks (
    chunk_id     BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    document_id  BIGINT NOT NULL REFERENCES ai.knowledge_documents(document_id) ON DELETE CASCADE,
    chunk_index  INTEGER NOT NULL CHECK (chunk_index >= 0),
    chunk_text   TEXT NOT NULL,
    content_hash TEXT,
    -- Los embeddings se guardan en un índice vectorial (pgvector/externo) con
    -- referencia estable a chunk_id; no se almacenan en línea en esta tabla.
    CONSTRAINT chunk_unico UNIQUE (document_id, chunk_index)
);

CREATE TABLE ai.question_answers (
    answer_id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    execution_id         BIGINT NOT NULL REFERENCES ai.ai_execution_runs(execution_id) ON DELETE CASCADE,
    assistant_message_id BIGINT REFERENCES ai.messages(message_id)                     ON DELETE SET NULL,
    validation_status    TEXT,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE ai.answer_sources (
    answer_id BIGINT NOT NULL REFERENCES ai.question_answers(answer_id) ON DELETE CASCADE,
    chunk_id  BIGINT NOT NULL REFERENCES ai.knowledge_chunks(chunk_id)  ON DELETE RESTRICT,
    PRIMARY KEY (answer_id, chunk_id)
);

CREATE TABLE ai.tool_definitions (
    tool_id      BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tool_name    TEXT NOT NULL UNIQUE,
    tool_version TEXT,
    description  TEXT,
    is_read_only BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE TABLE ai.tool_executions (
    tool_execution_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    execution_id      BIGINT NOT NULL REFERENCES ai.ai_execution_runs(execution_id) ON DELETE CASCADE,
    tool_id           BIGINT NOT NULL REFERENCES ai.tool_definitions(tool_id)       ON DELETE RESTRICT,
    started_at        TIMESTAMPTZ,
    completed_at      TIMESTAMPTZ,
    execution_status  TEXT,
    error_message     TEXT
);

-- =====================================================================
-- 12. SINCRONIZACIÓN OFFLINE (sync)
-- =====================================================================

CREATE TABLE sync.client_devices (
    client_device_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id          BIGINT NOT NULL REFERENCES iam.users(user_id) ON DELETE CASCADE,
    device_name      TEXT,
    registered_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at     TIMESTAMPTZ
);

CREATE TABLE sync.synchronization_batches (
    batch_id              BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    client_device_id      BIGINT NOT NULL REFERENCES sync.client_devices(client_device_id) ON DELETE CASCADE,
    started_at            TIMESTAMPTZ NOT NULL DEFAULT now(),
    completed_at          TIMESTAMPTZ,
    synchronization_status TEXT
);

CREATE TABLE sync.synchronization_operations (
    operation_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    batch_id        BIGINT NOT NULL REFERENCES sync.synchronization_batches(batch_id) ON DELETE CASCADE,
    entity_type     TEXT NOT NULL,
    entity_id       TEXT,
    operation_type  TEXT NOT NULL CHECK (operation_type IN ('insert', 'update', 'delete')),
    entity_version  BIGINT,
    idempotency_key TEXT NOT NULL UNIQUE,
    operation_payload JSONB,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at    TIMESTAMPTZ,
    operation_status TEXT
);

CREATE TABLE sync.synchronization_conflicts (
    conflict_id       BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    operation_id      BIGINT NOT NULL REFERENCES sync.synchronization_operations(operation_id) ON DELETE CASCADE,
    conflict_type     TEXT,
    detected_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at       TIMESTAMPTZ,
    resolution_status TEXT,
    resolution_details TEXT
);

-- =====================================================================
-- 13. CALIDAD DE DATOS, IMPORTACIÓN Y AUDITORÍA (dq)
-- =====================================================================

CREATE TABLE dq.import_batches (
    import_batch_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_filename  TEXT NOT NULL,
    source_file_hash TEXT,
    imported_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    import_status    TEXT,
    imported_by      BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL
);

CREATE TABLE dq.import_records (
    import_record_id  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    import_batch_id   BIGINT NOT NULL REFERENCES dq.import_batches(import_batch_id) ON DELETE CASCADE,
    source_sheet      TEXT,
    source_row_number INTEGER,
    original_record   JSONB,
    processing_status TEXT,
    error_message     TEXT
);

CREATE TABLE dq.data_dictionary (
    dictionary_id                  BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    source_sheet_name              TEXT,
    source_field_name              TEXT,
    source_data_type               TEXT,
    source_unit                    TEXT,
    required                       BOOLEAN,
    source_or_method               TEXT,
    scientific_or_operational_purpose TEXT
);

CREATE TABLE dq.quality_control_rules (
    rule_id               BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    variable              TEXT NOT NULL,
    valid_or_expected_range TEXT,
    unit                  TEXT,
    rule_type             TEXT,
    severity              TEXT,
    recommended_action    TEXT
);

CREATE TABLE dq.quality_control_results (
    qc_result_id   BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    observation_id BIGINT NOT NULL REFERENCES iot.iot_observations(observation_id) ON DELETE CASCADE,
    rule_id        BIGINT NOT NULL REFERENCES dq.quality_control_rules(rule_id)     ON DELETE RESTRICT,
    checked_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    passed         BOOLEAN NOT NULL,
    details        TEXT
);

CREATE TABLE dq.audit_logs (
    audit_id    BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    user_id     BIGINT REFERENCES iam.users(user_id) ON DELETE SET NULL,
    action      TEXT NOT NULL,
    entity_type TEXT,
    entity_id   TEXT,
    occurred_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    result      TEXT
    -- No se registran contraseñas, tokens ni información sensible de autenticación.
);

COMMIT;
