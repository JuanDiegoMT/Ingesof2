# AgroDecide — Diccionario de datos

Generado desde la base PostgreSQL implementada (`agrodecide`). Una fila por columna: nombre, tipo y obligatoriedad. Las llaves y relaciones se detallan en `schema.sql` y en el ERD.

## 1. Identidad y acceso (`iam`)

### `iam.permissions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `permission_id` | bigint | Sí |
| 2 | `permission_code` | text | Sí |
| 3 | `description` | text |  |

### `iam.refresh_tokens`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `token_id` | bigint | Sí |
| 2 | `user_id` | bigint | Sí |
| 3 | `token_hash` | text | Sí |
| 4 | `issued_at` | timestamp with time zone | Sí |
| 5 | `expires_at` | timestamp with time zone | Sí |
| 6 | `revoked_at` | timestamp with time zone |  |

### `iam.role_permissions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `role_id` | bigint | Sí |
| 2 | `permission_id` | bigint | Sí |

### `iam.roles`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `role_id` | bigint | Sí |
| 2 | `role_name` | text | Sí |
| 3 | `description` | text |  |

### `iam.user_roles`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `user_id` | bigint | Sí |
| 2 | `role_id` | bigint | Sí |

### `iam.users`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `user_id` | bigint | Sí |
| 2 | `username` | text | Sí |
| 3 | `email` | text | Sí |
| 4 | `full_name` | text | Sí |
| 5 | `password_hash` | text | Sí |
| 6 | `is_active` | boolean | Sí |
| 7 | `created_at` | timestamp with time zone | Sí |
| 8 | `updated_at` | timestamp with time zone | Sí |
| 9 | `last_login_at` | timestamp with time zone |  |

## 2. Fincas y geografía (`farm`)

### `farm.farm_members`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `farm_id` | bigint | Sí |
| 2 | `user_id` | bigint | Sí |
| 3 | `role_id` | bigint |  |
| 4 | `joined_at` | timestamp with time zone | Sí |

### `farm.farms`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `farm_id` | bigint | Sí |
| 2 | `location_id` | bigint |  |
| 3 | `farm_name` | text | Sí |
| 4 | `description` | text |  |
| 5 | `created_at` | timestamp with time zone | Sí |
| 6 | `updated_at` | timestamp with time zone | Sí |

### `farm.locations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `location_id` | bigint | Sí |
| 2 | `country` | text | Sí |
| 3 | `administrative_region` | text |  |
| 4 | `municipality` | text |  |
| 5 | `location_name` | text |  |
| 6 | `latitude` | numeric(9,6) |  |
| 7 | `longitude` | numeric(9,6) |  |
| 8 | `timezone` | text | Sí |

### `farm.plants`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `plant_id` | bigint | Sí |
| 2 | `plot_id` | bigint | Sí |
| 3 | `plant_code` | text | Sí |
| 4 | `created_at` | timestamp with time zone | Sí |

### `farm.plot_soil_profiles`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `soil_profile_id` | bigint | Sí |
| 2 | `plot_id` | bigint | Sí |
| 3 | `soil_type_id` | bigint |  |
| 4 | `sampled_at` | timestamp with time zone |  |
| 5 | `organic_matter_pct` | numeric(5,2) |  |
| 6 | `sand_pct` | numeric(5,2) |  |
| 7 | `silt_pct` | numeric(5,2) |  |
| 8 | `clay_pct` | numeric(5,2) |  |

### `farm.plots`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `plot_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `plot_code` | text | Sí |
| 4 | `plot_name` | text |  |
| 5 | `area_hectares` | numeric(10,4) |  |
| 6 | `latitude` | numeric(9,6) |  |
| 7 | `longitude` | numeric(9,6) |  |
| 8 | `is_active` | boolean | Sí |

### `farm.soil_types`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `soil_type_id` | bigint | Sí |
| 2 | `soil_type_name` | text | Sí |
| 3 | `description` | text |  |

### `farm.vw_plot_conditions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `plot_id` | bigint |  |
| 2 | `observed_at` | timestamp with time zone |  |
| 3 | `soil_moisture_vwc_pct` | numeric(5,2) |  |
| 4 | `soil_temperature_c` | numeric(6,2) |  |
| 5 | `soil_ph_calibrated` | numeric(4,2) |  |

## 3. Cultivos y producción (`crop`)

### `crop.crop_cycle_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `crop.crop_cycles`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_cycle_id` | bigint | Sí |
| 2 | `plot_id` | bigint | Sí |
| 3 | `variety_id` | bigint | Sí |
| 4 | `planting_date` | date | Sí |
| 5 | `expected_harvest_date` | date |  |
| 6 | `actual_end_date` | date |  |
| 7 | `planted_area_hectares` | numeric(10,4) |  |
| 8 | `initial_plant_count` | integer |  |
| 9 | `expected_yield_kg` | numeric(12,3) |  |
| 10 | `status_id` | bigint |  |

### `crop.crop_requirements`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `requirement_id` | bigint | Sí |
| 2 | `variety_id` | bigint | Sí |
| 3 | `crop_stage_id` | bigint | Sí |
| 4 | `minimum_temperature_c` | numeric(5,2) |  |
| 5 | `maximum_temperature_c` | numeric(5,2) |  |
| 6 | `minimum_soil_moisture_pct` | numeric(5,2) |  |
| 7 | `maximum_soil_moisture_pct` | numeric(5,2) |  |
| 8 | `minimum_ph` | numeric(4,2) |  |
| 9 | `maximum_ph` | numeric(4,2) |  |
| 10 | `water_requirement_mm` | numeric(8,2) |  |
| 11 | `source_reference` | text |  |

### `crop.crop_stage_history`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `stage_history_id` | bigint | Sí |
| 2 | `crop_cycle_id` | bigint | Sí |
| 3 | `crop_stage_id` | bigint | Sí |
| 4 | `started_at` | timestamp with time zone | Sí |
| 5 | `ended_at` | timestamp with time zone |  |

### `crop.crop_stages`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_stage_id` | bigint | Sí |
| 2 | `stage_name` | text | Sí |
| 3 | `description` | text |  |

### `crop.crop_varieties`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `variety_id` | bigint | Sí |
| 2 | `crop_id` | bigint | Sí |
| 3 | `variety_name` | text | Sí |
| 4 | `description` | text |  |

### `crop.crops`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_id` | bigint | Sí |
| 2 | `common_name` | text | Sí |
| 3 | `scientific_name` | text |  |
| 4 | `description` | text |  |

### `crop.harvests`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `harvest_id` | bigint | Sí |
| 2 | `crop_cycle_id` | bigint | Sí |
| 3 | `harvest_date` | date | Sí |
| 4 | `gross_weight_kg` | numeric(12,3) | Sí |
| 5 | `rejected_weight_kg` | numeric(12,3) | Sí |
| 6 | `notes` | text |  |

### `crop.vw_crop_cycle_progress`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_cycle_id` | bigint |  |
| 2 | `plot_id` | bigint |  |
| 3 | `variety_id` | bigint |  |
| 4 | `planting_date` | date |  |
| 5 | `expected_harvest_date` | date |  |
| 6 | `status_name` | text |  |
| 7 | `etapa_actual` | text |  |

### `crop.vw_crop_production`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_cycle_id` | bigint |  |
| 2 | `plot_id` | bigint |  |
| 3 | `produccion_bruta_kg` |  |  |
| 4 | `rechazo_kg` |  |  |
| 5 | `produccion_neta_kg` |  |  |

## 4. Infraestructura de monitoreo (`monitor`)

### `monitor.connection_types`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `connection_type_id` | bigint | Sí |
| 2 | `connection_name` | text | Sí |

### `monitor.device_components`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `device_id` | bigint | Sí |
| 2 | `component_id` | bigint | Sí |

### `monitor.device_deployments`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `deployment_id` | bigint | Sí |
| 2 | `device_id` | bigint | Sí |
| 3 | `plot_id` | bigint | Sí |
| 4 | `period_id` | bigint |  |
| 5 | `connection_type_id` | bigint |  |
| 6 | `sensor_depth_cm` | numeric(6,2) |  |
| 7 | `sampling_interval_minutes` | integer |  |
| 8 | `latency_target_seconds` | integer |  |
| 9 | `telemetry_availability_target` | numeric(5,2) |  |
| 10 | `deployed_at` | timestamp with time zone |  |
| 11 | `removed_at` | timestamp with time zone |  |

### `monitor.devices`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `device_id` | bigint | Sí |
| 2 | `device_code` | text | Sí |
| 3 | `sensor_node_serial` | text |  |
| 4 | `device_name` | text |  |
| 5 | `created_at` | timestamp with time zone | Sí |

### `monitor.firmware_versions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `firmware_id` | bigint | Sí |
| 2 | `firmware_version` | text | Sí |

### `monitor.gateways`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `gateway_id` | bigint | Sí |
| 2 | `gateway_code` | text | Sí |
| 3 | `connection_type_id` | bigint |  |

### `monitor.hardware_components`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `component_id` | bigint | Sí |
| 2 | `component_name` | text | Sí |
| 3 | `component_category` | text |  |

### `monitor.monitoring_periods`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `period_id` | bigint | Sí |
| 2 | `station_id` | bigint | Sí |
| 3 | `start_date` | date | Sí |
| 4 | `end_date` | date |  |

### `monitor.monitoring_stations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `station_id` | bigint | Sí |
| 2 | `location_id` | bigint |  |
| 3 | `station_code` | text | Sí |
| 4 | `hydroclimatic_source` | text |  |
| 5 | `data_source_note` | text |  |

### `monitor.sensor_types`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `sensor_type_id` | bigint | Sí |
| 2 | `sensor_type_name` | text | Sí |
| 3 | `unit_id` | bigint |  |

### `monitor.sensors`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `sensor_id` | bigint | Sí |
| 2 | `device_id` | bigint | Sí |
| 3 | `sensor_type_id` | bigint | Sí |
| 4 | `component_id` | bigint |  |
| 5 | `sensor_serial` | text |  |
| 6 | `installed_at` | timestamp with time zone |  |
| 7 | `removed_at` | timestamp with time zone |  |

### `monitor.station_components`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `station_id` | bigint | Sí |
| 2 | `component_id` | bigint | Sí |

### `monitor.station_plot_assignments`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `assignment_id` | bigint | Sí |
| 2 | `station_id` | bigint | Sí |
| 3 | `plot_id` | bigint | Sí |
| 4 | `valid_from` | date |  |
| 5 | `valid_until` | date |  |

### `monitor.units`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `unit_id` | bigint | Sí |
| 2 | `unit_symbol` | text | Sí |
| 3 | `unit_name` | text |  |

### `monitor.vw_device_health`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `device_id` | bigint |  |
| 2 | `device_code` | text |  |
| 3 | `ultima_calibracion` | timestamp with time zone |  |
| 4 | `ultimo_mantenimiento` | timestamp with time zone |  |
| 5 | `proximo_mantenimiento` | timestamp with time zone |  |

## 5. Observaciones ambientales (`env`)

### `env.daily_soil_measurements`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `daily_soil_id` | bigint | Sí |
| 2 | `daily_id` | bigint | Sí |
| 3 | `depth_layer_id` | bigint | Sí |
| 4 | `soil_temperature_mean_c` | numeric(6,2) |  |
| 5 | `soil_moisture_mean_m3_m3` | numeric(5,4) |  |

### `env.daily_weather_observations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `daily_id` | bigint | Sí |
| 2 | `station_id` | bigint | Sí |
| 3 | `observation_date` | date | Sí |
| 4 | `temperature_2m_mean_c` | numeric(6,2) |  |
| 5 | `temperature_2m_max_c` | numeric(6,2) |  |
| 6 | `temperature_2m_min_c` | numeric(6,2) |  |
| 7 | `relative_humidity_2m_mean_pct` | numeric(5,2) |  |
| 8 | `dew_point_2m_mean_c` | numeric(6,2) |  |
| 9 | `precipitation_sum_mm` | numeric(8,3) |  |
| 10 | `rain_sum_mm` | numeric(8,3) |  |
| 11 | `precipitation_hours_h` | numeric(5,2) |  |
| 12 | `shortwave_radiation_sum_mj_m2` | numeric(9,3) |  |
| 13 | `et0_fao_evapotranspiration_mm` | numeric(8,3) |  |
| 14 | `wind_speed_10m_mean_kmh` | numeric(7,2) |  |
| 15 | `wind_speed_10m_max_kmh` | numeric(7,2) |  |
| 16 | `wind_gusts_10m_max_kmh` | numeric(7,2) |  |
| 17 | `surface_pressure_mean_hpa` | numeric(8,2) |  |

### `env.hourly_soil_measurements`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `hourly_soil_id` | bigint | Sí |
| 2 | `hourly_id` | bigint | Sí |
| 3 | `depth_layer_id` | bigint | Sí |
| 4 | `soil_temperature_c` | numeric(6,2) |  |
| 5 | `soil_moisture_m3_m3` | numeric(5,4) |  |

### `env.hourly_weather_observations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `hourly_id` | bigint | Sí |
| 2 | `station_id` | bigint | Sí |
| 3 | `observed_at` | timestamp with time zone | Sí |
| 4 | `temperature_2m_c` | numeric(6,2) |  |
| 5 | `relative_humidity_2m_pct` | numeric(5,2) |  |
| 6 | `dew_point_2m_c` | numeric(6,2) |  |
| 7 | `precipitation_mm` | numeric(8,3) |  |
| 8 | `rain_mm` | numeric(8,3) |  |
| 9 | `et0_fao_evapotranspiration_mm` | numeric(8,3) |  |
| 10 | `vapour_pressure_deficit_kpa` | numeric(8,3) |  |
| 11 | `wind_speed_10m_kmh` | numeric(7,2) |  |
| 12 | `shortwave_radiation_w_m2` | numeric(9,2) |  |
| 13 | `day_night_proxy` | text |  |

### `env.soil_depth_layers`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `depth_layer_id` | bigint | Sí |
| 2 | `minimum_depth_cm` | numeric(6,2) | Sí |
| 3 | `maximum_depth_cm` | numeric(6,2) | Sí |

### `env.vw_daily_environment`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `daily_id` | bigint |  |
| 2 | `station_id` | bigint |  |
| 3 | `observation_date` | date |  |
| 4 | `temperature_2m_mean_c` | numeric(6,2) |  |
| 5 | `temperature_2m_max_c` | numeric(6,2) |  |
| 6 | `temperature_2m_min_c` | numeric(6,2) |  |
| 7 | `precipitation_sum_mm` | numeric(8,3) |  |
| 8 | `et0_fao_evapotranspiration_mm` | numeric(8,3) |  |
| 9 | `water_balance_mm` |  |  |
| 10 | `minimum_depth_cm` | numeric(6,2) |  |
| 11 | `maximum_depth_cm` | numeric(6,2) |  |
| 12 | `soil_temperature_mean_c` | numeric(6,2) |  |
| 13 | `soil_moisture_mean_m3_m3` | numeric(5,4) |  |

### `env.vw_hourly_environment`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `hourly_id` | bigint |  |
| 2 | `station_id` | bigint |  |
| 3 | `observed_at` | timestamp with time zone |  |
| 4 | `temperature_2m_c` | numeric(6,2) |  |
| 5 | `relative_humidity_2m_pct` | numeric(5,2) |  |
| 6 | `precipitation_mm` | numeric(8,3) |  |
| 7 | `et0_fao_evapotranspiration_mm` | numeric(8,3) |  |
| 8 | `water_balance_mm` |  |  |
| 9 | `minimum_depth_cm` | numeric(6,2) |  |
| 10 | `maximum_depth_cm` | numeric(6,2) |  |
| 11 | `soil_temperature_c` | numeric(6,2) |  |
| 12 | `soil_moisture_m3_m3` | numeric(5,4) |  |

### `env.vw_monthly_summary`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `station_id` | bigint |  |
| 2 | `month` | date |  |
| 3 | `dias_con_datos` | bigint |  |
| 4 | `temp_media_c` |  |  |
| 5 | `precipitacion_total_mm` |  |  |
| 6 | `et0_total_mm` |  |  |

## 6. Mediciones IoT y telemetría (`iot`)

### `iot.calibration_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `calibration_status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `iot.delivery_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `delivery_status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `iot.iot_observations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `observation_id` | bigint | Sí |
| 2 | `deployment_id` | bigint | Sí |
| 3 | `plant_id` | bigint |  |
| 4 | `firmware_id` | bigint |  |
| 5 | `calibration_status_id` | bigint |  |
| 6 | `maintenance_status_id` | bigint |  |
| 7 | `observed_at` | timestamp with time zone | Sí |
| 8 | `latitude` | numeric(9,6) |  |
| 9 | `longitude` | numeric(9,6) |  |
| 10 | `soil_moisture_raw` | numeric(12,4) |  |
| 11 | `soil_moisture_vwc_pct` | numeric(5,2) |  |
| 12 | `soil_temperature_c` | numeric(6,2) |  |
| 13 | `soil_ph_raw` | numeric(12,4) |  |
| 14 | `soil_ph_calibrated` | numeric(4,2) |  |

### `iot.maintenance_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `maintenance_status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `iot.power_measurements`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `observation_id` | bigint | Sí |
| 2 | `battery_voltage_v` | numeric(6,3) |  |
| 3 | `current_sleep_ma` | numeric(10,4) |  |
| 4 | `current_measurement_ma` | numeric(10,4) |  |
| 5 | `current_transmission_ma` | numeric(10,4) |  |

### `iot.telemetry_packets`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `telemetry_id` | bigint | Sí |
| 2 | `observation_id` | bigint | Sí |
| 3 | `gateway_id` | bigint |  |
| 4 | `delivery_status_id` | bigint |  |
| 5 | `packet_id_sent` | text |  |
| 6 | `packet_id_received` | text |  |
| 7 | `node_timestamp` | timestamp with time zone |  |
| 8 | `platform_received_timestamp` | timestamp with time zone |  |
| 9 | `payload_size_bytes` | integer |  |
| 10 | `rssi_dbm` | numeric(6,2) |  |
| 11 | `snr_db` | numeric(6,2) |  |

### `iot.vw_iot_observations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `observation_id` | bigint |  |
| 2 | `observed_at` | timestamp with time zone |  |
| 3 | `deployment_id` | bigint |  |
| 4 | `plot_id` | bigint |  |
| 5 | `device_code` | text |  |
| 6 | `soil_moisture_vwc_pct` | numeric(5,2) |  |
| 7 | `soil_temperature_c` | numeric(6,2) |  |
| 8 | `soil_ph_calibrated` | numeric(4,2) |  |
| 9 | `plant_id` | bigint |  |

### `iot.vw_telemetry_availability`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `deployment_id` | bigint |  |
| 2 | `observaciones` | bigint |  |
| 3 | `recibidas` | bigint |  |
| 4 | `disponibilidad_pct` |  |  |

## 7. Calibración y mantenimiento (`calib`)

### `calib.calibration_methods`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `method_id` | bigint | Sí |
| 2 | `sensor_type_id` | bigint |  |
| 3 | `method_name` | text | Sí |

### `calib.calibrations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `calibration_id` | bigint | Sí |
| 2 | `calibration_code` | text | Sí |
| 3 | `device_id` | bigint | Sí |
| 4 | `sensor_id` | bigint |  |
| 5 | `method_id` | bigint |  |
| 6 | `operator_id` | bigint |  |
| 7 | `calibration_status_id` | bigint |  |
| 8 | `calibration_date` | timestamp with time zone |  |
| 9 | `reference_value` | numeric(12,4) |  |
| 10 | `raw_reading` | numeric(12,4) |  |
| 11 | `calibrated_value` | numeric(12,4) |  |
| 12 | `slope` | numeric(12,6) |  |
| 13 | `intercept` | numeric(12,6) |  |
| 14 | `temperature_compensation_applied` | boolean | Sí |

### `calib.maintenance_records`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `maintenance_id` | bigint | Sí |
| 2 | `device_id` | bigint | Sí |
| 3 | `operator_id` | bigint |  |
| 4 | `maintenance_status_id` | bigint |  |
| 5 | `performed_at` | timestamp with time zone |  |
| 6 | `description` | text |  |
| 7 | `next_maintenance_at` | timestamp with time zone |  |

### `calib.operators`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `operator_id` | bigint | Sí |
| 2 | `user_id` | bigint |  |
| 3 | `operator_code` | text | Sí |

### `calib.vw_calibration_analysis`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `calibration_id` | bigint |  |
| 2 | `calibration_code` | text |  |
| 3 | `device_id` | bigint |  |
| 4 | `sensor_id` | bigint |  |
| 5 | `reference_value` | numeric(12,4) |  |
| 6 | `raw_reading` | numeric(12,4) |  |
| 7 | `calibrated_value` | numeric(12,4) |  |
| 8 | `calibration_residual` |  |  |
| 9 | `absolute_error` |  |  |
| 10 | `slope` | numeric(12,6) |  |
| 11 | `intercept` | numeric(12,6) |  |
| 12 | `calibration_date` | timestamp with time zone |  |

## 8. Actividades agrícolas (`ops`)

### `ops.agricultural_tasks`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `task_id` | bigint | Sí |
| 2 | `crop_cycle_id` | bigint | Sí |
| 3 | `event_type_id` | bigint |  |
| 4 | `assigned_user_id` | bigint |  |
| 5 | `description` | text |  |
| 6 | `scheduled_at` | timestamp with time zone |  |
| 7 | `completed_at` | timestamp with time zone |  |
| 8 | `status_id` | bigint |  |

### `ops.event_types`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `event_type_id` | bigint | Sí |
| 2 | `event_type_name` | text | Sí |
| 3 | `unit_id` | bigint |  |

### `ops.field_events`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `event_id` | bigint | Sí |
| 2 | `event_code` | text | Sí |
| 3 | `plot_id` | bigint | Sí |
| 4 | `crop_cycle_id` | bigint |  |
| 5 | `event_type_id` | bigint | Sí |
| 6 | `crop_stage_id` | bigint |  |
| 7 | `operator_id` | bigint |  |
| 8 | `start_datetime` | timestamp with time zone |  |
| 9 | `end_datetime` | timestamp with time zone |  |
| 10 | `amount` | numeric(14,4) |  |
| 11 | `notes` | text |  |

### `ops.task_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `ops.vw_field_events`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `event_id` | bigint |  |
| 2 | `event_code` | text |  |
| 3 | `plot_id` | bigint |  |
| 4 | `crop_cycle_id` | bigint |  |
| 5 | `event_type_name` | text |  |
| 6 | `start_datetime` | timestamp with time zone |  |
| 7 | `end_datetime` | timestamp with time zone |  |
| 8 | `amount` | numeric(14,4) |  |
| 9 | `unit_symbol` | text |  |

### `ops.vw_pending_agricultural_tasks`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `task_id` | bigint |  |
| 2 | `crop_cycle_id` | bigint |  |
| 3 | `description` | text |  |
| 4 | `scheduled_at` | timestamp with time zone |  |
| 5 | `status_name` | text |  |

## 9. Gestión financiera (`fin`)

### `fin.currencies`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `currency_id` | bigint | Sí |
| 2 | `currency_code` | text | Sí |
| 3 | `currency_name` | text |  |

### `fin.customers`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `customer_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `customer_name` | text | Sí |
| 4 | `contact_information` | text |  |

### `fin.financial_categories`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `category_id` | bigint | Sí |
| 2 | `category_name` | text | Sí |
| 3 | `category_type` | text | Sí |

### `fin.financial_transactions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `transaction_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `category_id` | bigint | Sí |
| 4 | `currency_id` | bigint | Sí |
| 5 | `transaction_date` | date | Sí |
| 6 | `amount` | numeric(16,2) | Sí |
| 7 | `description` | text |  |
| 8 | `reference_number` | text |  |
| 9 | `created_by` | bigint |  |
| 10 | `created_at` | timestamp with time zone | Sí |

### `fin.sale_items`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `sale_item_id` | bigint | Sí |
| 2 | `sale_id` | bigint | Sí |
| 3 | `harvest_id` | bigint |  |
| 4 | `quantity_kg` | numeric(12,3) | Sí |
| 5 | `unit_price` | numeric(16,2) | Sí |

### `fin.sales`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `sale_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `customer_id` | bigint |  |
| 4 | `currency_id` | bigint | Sí |
| 5 | `sale_date` | date | Sí |
| 6 | `status` | text | Sí |

### `fin.suppliers`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `supplier_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `supplier_name` | text | Sí |
| 4 | `contact_information` | text |  |

### `fin.transaction_allocations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `allocation_id` | bigint | Sí |
| 2 | `transaction_id` | bigint | Sí |
| 3 | `crop_cycle_id` | bigint | Sí |
| 4 | `allocated_amount` | numeric(16,2) | Sí |

### `fin.vw_crop_profitability`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `crop_cycle_id` | bigint |  |
| 2 | `ingreso_ventas` |  |  |
| 3 | `egreso_asignado` |  |  |
| 4 | `utilidad` |  |  |
| 5 | `produccion_neta_kg` |  |  |
| 6 | `costo_por_kg` |  |  |

### `fin.vw_farm_financial_summary`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `farm_id` | bigint |  |
| 2 | `ingresos` |  |  |
| 3 | `egresos` |  |  |
| 4 | `utilidad` |  |  |

## 10. Inventario (`inv`)

### `inv.inventory_movement_types`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `movement_type_id` | bigint | Sí |
| 2 | `movement_type_name` | text | Sí |
| 3 | `movement_direction` | text | Sí |

### `inv.inventory_movements`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `movement_id` | bigint | Sí |
| 2 | `warehouse_id` | bigint | Sí |
| 3 | `product_id` | bigint | Sí |
| 4 | `movement_type_id` | bigint | Sí |
| 5 | `field_event_id` | bigint |  |
| 6 | `quantity` | numeric(14,4) | Sí |
| 7 | `unit_cost` | numeric(16,2) |  |
| 8 | `occurred_at` | timestamp with time zone | Sí |
| 9 | `created_by` | bigint |  |

### `inv.product_categories`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `product_category_id` | bigint | Sí |
| 2 | `category_name` | text | Sí |

### `inv.products`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `product_id` | bigint | Sí |
| 2 | `product_category_id` | bigint |  |
| 3 | `unit_id` | bigint |  |
| 4 | `product_name` | text | Sí |
| 5 | `description` | text |  |

### `inv.vw_inventory_stock`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `warehouse_id` | bigint |  |
| 2 | `product_id` | bigint |  |
| 3 | `stock_disponible` |  |  |

### `inv.warehouses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `warehouse_id` | bigint | Sí |
| 2 | `farm_id` | bigint | Sí |
| 3 | `warehouse_name` | text | Sí |

## 11. Interacciones de IA (`ai`)

### `ai.ai_execution_runs`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `execution_id` | bigint | Sí |
| 2 | `request_id` | bigint | Sí |
| 3 | `model_id` | bigint |  |
| 4 | `started_at` | timestamp with time zone |  |
| 5 | `completed_at` | timestamp with time zone |  |
| 6 | `confidence_score` | numeric(5,4) |  |
| 7 | `execution_status` | text |  |
| 8 | `error_message` | text |  |

### `ai.ai_models`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `model_id` | bigint | Sí |
| 2 | `model_name` | text | Sí |
| 3 | `model_version` | text |  |
| 4 | `execution_type` | text | Sí |
| 5 | `provider` | text |  |

### `ai.answer_sources`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `answer_id` | bigint | Sí |
| 2 | `chunk_id` | bigint | Sí |

### `ai.conversations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `conversation_id` | bigint | Sí |
| 2 | `user_id` | bigint | Sí |
| 3 | `title` | text |  |
| 4 | `created_at` | timestamp with time zone | Sí |
| 5 | `updated_at` | timestamp with time zone | Sí |

### `ai.knowledge_chunks`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `chunk_id` | bigint | Sí |
| 2 | `document_id` | bigint | Sí |
| 3 | `chunk_index` | integer | Sí |
| 4 | `chunk_text` | text | Sí |
| 5 | `content_hash` | text |  |

### `ai.knowledge_documents`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `document_id` | bigint | Sí |
| 2 | `source_id` | bigint |  |
| 3 | `document_title` | text | Sí |
| 4 | `content_hash` | text |  |
| 5 | `document_version` | text |  |

### `ai.knowledge_sources`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `source_id` | bigint | Sí |
| 2 | `source_name` | text | Sí |
| 3 | `source_url` | text |  |
| 4 | `publisher` | text |  |
| 5 | `publication_date` | date |  |
| 6 | `retrieved_at` | timestamp with time zone |  |

### `ai.messages`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `message_id` | bigint | Sí |
| 2 | `conversation_id` | bigint | Sí |
| 3 | `message_role` | text | Sí |
| 4 | `message_content` | text | Sí |
| 5 | `created_at` | timestamp with time zone | Sí |

### `ai.question_answers`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `answer_id` | bigint | Sí |
| 2 | `execution_id` | bigint | Sí |
| 3 | `assistant_message_id` | bigint |  |
| 4 | `validation_status` | text |  |
| 5 | `created_at` | timestamp with time zone | Sí |

### `ai.question_requests`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `request_id` | bigint | Sí |
| 2 | `user_message_id` | bigint | Sí |
| 3 | `status_id` | bigint |  |
| 4 | `connectivity_mode` | text |  |
| 5 | `created_at` | timestamp with time zone | Sí |
| 6 | `processed_at` | timestamp with time zone |  |

### `ai.question_statuses`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `status_id` | bigint | Sí |
| 2 | `status_name` | text | Sí |

### `ai.tool_definitions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `tool_id` | bigint | Sí |
| 2 | `tool_name` | text | Sí |
| 3 | `tool_version` | text |  |
| 4 | `description` | text |  |
| 5 | `is_read_only` | boolean | Sí |

### `ai.tool_executions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `tool_execution_id` | bigint | Sí |
| 2 | `execution_id` | bigint | Sí |
| 3 | `tool_id` | bigint | Sí |
| 4 | `started_at` | timestamp with time zone |  |
| 5 | `completed_at` | timestamp with time zone |  |
| 6 | `execution_status` | text |  |
| 7 | `error_message` | text |  |

### `ai.vw_pending_ai_questions`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `request_id` | bigint |  |
| 2 | `user_message_id` | bigint |  |
| 3 | `status_name` | text |  |
| 4 | `connectivity_mode` | text |  |
| 5 | `created_at` | timestamp with time zone |  |

## 12. Sincronización offline (`sync`)

### `sync.client_devices`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `client_device_id` | bigint | Sí |
| 2 | `user_id` | bigint | Sí |
| 3 | `device_name` | text |  |
| 4 | `registered_at` | timestamp with time zone | Sí |
| 5 | `last_seen_at` | timestamp with time zone |  |

### `sync.synchronization_batches`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `batch_id` | bigint | Sí |
| 2 | `client_device_id` | bigint | Sí |
| 3 | `started_at` | timestamp with time zone | Sí |
| 4 | `completed_at` | timestamp with time zone |  |
| 5 | `synchronization_status` | text |  |

### `sync.synchronization_conflicts`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `conflict_id` | bigint | Sí |
| 2 | `operation_id` | bigint | Sí |
| 3 | `conflict_type` | text |  |
| 4 | `detected_at` | timestamp with time zone | Sí |
| 5 | `resolved_at` | timestamp with time zone |  |
| 6 | `resolution_status` | text |  |
| 7 | `resolution_details` | text |  |

### `sync.synchronization_operations`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `operation_id` | bigint | Sí |
| 2 | `batch_id` | bigint | Sí |
| 3 | `entity_type` | text | Sí |
| 4 | `entity_id` | text |  |
| 5 | `operation_type` | text | Sí |
| 6 | `entity_version` | bigint |  |
| 7 | `idempotency_key` | text | Sí |
| 8 | `operation_payload` | jsonb |  |
| 9 | `created_at` | timestamp with time zone | Sí |
| 10 | `processed_at` | timestamp with time zone |  |
| 11 | `operation_status` | text |  |

### `sync.vw_synchronization_status`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `batch_id` | bigint |  |
| 2 | `client_device_id` | bigint |  |
| 3 | `synchronization_status` | text |  |
| 4 | `operaciones` | bigint |  |
| 5 | `procesadas` | bigint |  |
| 6 | `conflictos` | bigint |  |

## 13. Calidad de datos y auditoría (`dq`)

### `dq.audit_logs`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `audit_id` | bigint | Sí |
| 2 | `user_id` | bigint |  |
| 3 | `action` | text | Sí |
| 4 | `entity_type` | text |  |
| 5 | `entity_id` | text |  |
| 6 | `occurred_at` | timestamp with time zone | Sí |
| 7 | `result` | text |  |

### `dq.data_dictionary`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `dictionary_id` | bigint | Sí |
| 2 | `source_sheet_name` | text |  |
| 3 | `source_field_name` | text |  |
| 4 | `source_data_type` | text |  |
| 5 | `source_unit` | text |  |
| 6 | `required` | boolean |  |
| 7 | `source_or_method` | text |  |
| 8 | `scientific_or_operational_purpose` | text |  |

### `dq.import_batches`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `import_batch_id` | bigint | Sí |
| 2 | `source_filename` | text | Sí |
| 3 | `source_file_hash` | text |  |
| 4 | `imported_at` | timestamp with time zone | Sí |
| 5 | `import_status` | text |  |
| 6 | `imported_by` | bigint |  |

### `dq.import_records`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `import_record_id` | bigint | Sí |
| 2 | `import_batch_id` | bigint | Sí |
| 3 | `source_sheet` | text |  |
| 4 | `source_row_number` | integer |  |
| 5 | `original_record` | jsonb |  |
| 6 | `processing_status` | text |  |
| 7 | `error_message` | text |  |

### `dq.quality_control_results`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `qc_result_id` | bigint | Sí |
| 2 | `observation_id` | bigint | Sí |
| 3 | `rule_id` | bigint | Sí |
| 4 | `checked_at` | timestamp with time zone | Sí |
| 5 | `passed` | boolean | Sí |
| 6 | `details` | text |  |

### `dq.quality_control_rules`

| # | Columna | Tipo | Obligatoria |
|---|---------|------|-------------|
| 1 | `rule_id` | bigint | Sí |
| 2 | `variable` | text | Sí |
| 3 | `valid_or_expected_range` | text |  |
| 4 | `unit` | text |  |
| 5 | `rule_type` | text |  |
| 6 | `severity` | text |  |
| 7 | `recommended_action` | text |  |
