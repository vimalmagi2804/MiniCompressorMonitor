CREATE TABLE IF NOT EXISTS compressor_readings (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    gateway_id     TEXT    NOT NULL,
    slave_id       TEXT    NOT NULL,
    run_state      INTEGER NOT NULL,
    air_pressure   REAL    NOT NULL,
    discharge_temp REAL    NOT NULL,
    motor_power_w  REAL    NOT NULL,
    received_at    TEXT    NOT NULL
);