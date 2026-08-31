# Data Dictionary — Smart Manufacturing Intelligence Platform

## Overview

This document describes every table, column, and data type in the platform's
TimescaleDB database. Each entry includes a plain-English description of what
the data represents on the shop floor.

**Database:** `smi_db` (TimescaleDB / PostgreSQL 15)  
**Connection:** `postgresql://smi_user:***@localhost:5432/smi_db`

---

## 1. Telemetry Data (Time-Series)

### Table: `raw_readings` _(hypertable)_

Stores every sensor reading collected from the shop floor in real time.
Partitioned by `timestamp_utc` using TimescaleDB hypertable for efficient
time-range queries. This is the highest-resolution data available.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | `BIGINT GENERATED ALWAYS AS IDENTITY` | NO | Auto-generated surrogate key for each reading |
| `tag_id` | `TEXT` | NO | Unique signal identifier, e.g. `spindle_temperature`, `hydraulic_pressure` — represents a specific sensor or data point on a machine |
| `value` | `DOUBLE PRECISION` | NO | The numeric reading value in engineering units (e.g. 42.5 for 42.5°C) |
| `unit` | `TEXT` | YES | Engineering unit of the reading (°C, bar, rpm, mm/s, A, m/min, parts). NULL if unit is unknown |
| `source_protocol` | `TEXT` | NO | Industrial protocol that produced this reading: `opcua` (OPC UA), `modbus` (Modbus TCP), or `mqtt` (MQTT) |
| `machine_id` | `TEXT` | NO | Identifier of the machine/equipment that produced this reading, e.g. `cnc-machine-01`, `conveyor-line-01` |
| `timestamp_utc` | `TIMESTAMPTZ` | NO | Exact UTC timestamp when the reading was taken on the shop floor. This is the hypertable partition key |
| `quality` | `TEXT` | NO | Signal quality flag: `good` (reliable reading), `uncertain` (sensor may be drifting), `bad` (known communication error). Default: `good` |

**Indexes:**
- `idx_readings_machine_tag_time` — Composite on `(machine_id, tag_id, timestamp_utc DESC)` — optimized for the primary analytics query pattern: "give me all readings for a specific machine and signal in a time range"

**Retention:** Raw sub-minute data is automatically dropped after **30 days**.

---

### Continuous Aggregate: `readings_1min_agg`

Pre-computed 1-minute statistical rollups of raw readings. Automatically
refreshed by TimescaleDB every 5 minutes. Used by the analytics layer for
trend analysis, OEE calculations, and dashboards that don't need sub-minute
resolution.

| Column | Type | Description |
|--------|------|-------------|
| `bucket` | `TIMESTAMPTZ` | Start of the 1-minute time bucket |
| `machine_id` | `TEXT` | Machine that produced the readings |
| `tag_id` | `TEXT` | Signal identifier |
| `avg_value` | `DOUBLE PRECISION` | Average reading value in this minute |
| `min_value` | `DOUBLE PRECISION` | Minimum reading value in this minute |
| `max_value` | `DOUBLE PRECISION` | Maximum reading value in this minute |
| `sample_count` | `BIGINT` | Number of raw readings aggregated into this bucket |

**Refresh policy:** Every 5 minutes, covering the last 15 minutes of data.  
**Retention:** 1-minute rollups are automatically dropped after **1 year**.

---

## 2. Equipment Metadata (Relational)

### Table: `lines`

Production lines on the shop floor. A line is a sequence of machines that
together produce a product (e.g. "Assembly Line A", "CNC Cell 3").

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `line_id` | `TEXT` | NO (PK) | Unique production line identifier |
| `name` | `TEXT` | NO | Human-readable line name displayed on dashboards and reports |
| `plant_id` | `TEXT` | NO | Factory/plant this line belongs to, for multi-site deployments |

---

### Table: `machines`

Individual machines/equipment on the shop floor. Each machine belongs to
exactly one production line and produces telemetry readings.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `machine_id` | `TEXT` | NO (PK) | Equipment identifier — must match `machine_id` in telemetry readings |
| `name` | `TEXT` | NO | Human-readable machine name (e.g. "CNC Mill #1", "Conveyor Belt A") |
| `line_id` | `TEXT` | YES (FK → `lines`) | Production line this machine is installed on |
| `machine_type` | `TEXT` | NO | Equipment category: `cnc`, `conveyor`, `press`, `robot`, `oven`, etc. |

---

## 3. Production Context (Relational)

### Table: `shifts`

Operator shifts on each production line. Used by the context-join service
to determine which operator/shift was responsible for readings in a time range.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `shift_id` | `TEXT` | NO (PK) | Unique shift identifier |
| `line_id` | `TEXT` | YES (FK → `lines`) | Production line this shift covers |
| `start_time` | `TIMESTAMPTZ` | NO | When the shift started |
| `end_time` | `TIMESTAMPTZ` | NO | When the shift ended (or is scheduled to end) |
| `operator_name` | `TEXT` | YES | Name of the operator on duty during this shift |

---

### Table: `products`

Product catalog — the items manufactured on the shop floor.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `sku` | `TEXT` | NO (PK) | Stock-keeping unit — unique product code |
| `name` | `TEXT` | NO | Product display name |
| `target_cycle_time_seconds` | `DOUBLE PRECISION` | YES | Ideal cycle time in seconds for one unit — used by OEE Performance calculation |

---

### Table: `batches`

Production batches — a run of a specific product on a specific line.
Used to track planned vs. actual output and associate readings with
what was being manufactured.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `batch_id` | `TEXT` | NO (PK) | Unique batch/work-order identifier |
| `sku` | `TEXT` | YES (FK → `products`) | Product being manufactured in this batch |
| `line_id` | `TEXT` | YES (FK → `lines`) | Production line running this batch |
| `start_time` | `TIMESTAMPTZ` | NO | When the batch started |
| `end_time` | `TIMESTAMPTZ` | YES | When the batch ended. NULL if still in progress |
| `planned_quantity` | `INTEGER` | YES | Target number of units to produce |

---

## 4. Context-Join Output (Time-Series)

### Table: `reading_context` _(hypertable)_

Maps each raw reading's timestamp to the active shift and batch on that
machine's production line. Populated asynchronously by the context-join
service. Joined with `raw_readings` for OEE and per-shift/per-batch analytics.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `timestamp_utc` | `TIMESTAMPTZ` | NO (PK) | Timestamp of the raw reading being contextualized |
| `machine_id` | `TEXT` | NO (PK) | Machine that produced the reading |
| `shift_id` | `TEXT` | YES (FK → `shifts`) | Shift that was active on the machine's line at this timestamp. NULL if no shift was active |
| `batch_id` | `TEXT` | YES (FK → `batches`) | Batch that was running on the machine's line at this timestamp. NULL if no batch was active |

**Indexes:**
- `idx_context_machine_time` — `(machine_id, timestamp_utc DESC)`

---

## 5. Internal Metadata

### Table: `_context_watermark`

Internal bookkeeping table for the context-join service. Tracks the
latest timestamp that has been processed so the service can resume
from where it left off after a restart.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | `INTEGER` | NO (PK) | Always 1 — single-row table |
| `last_processed` | `TIMESTAMPTZ` | NO | Most recent raw_readings timestamp that has been context-joined (legacy) |
| `last_id` | `BIGINT` | NO | Most recent raw_readings id that has been context-joined |
| `updated_at` | `TIMESTAMPTZ` | NO | When this watermark was last updated |

---

## 6. Retention Policy Summary

| Data | Resolution | Retention | Rationale |
|------|-----------|-----------|----------|
| `raw_readings` | Sub-second (as received) | **30 days** | Full-resolution data for debugging, detailed analysis, and ML feature engineering |
| `readings_1min_agg` | 1-minute averages/min/max | **1 year** | Sufficient for trend analysis, shift reports, and OEE dashboards beyond 30 days |
| `reading_context` | Per-reading | **30 days** | Context only meaningful alongside raw readings; dropped on same schedule |

Retention is enforced automatically by TimescaleDB background workers.
No manual cleanup or cron jobs required.

---

### Table: `anomaly_events` _(hypertable)_

Stores anomalous sensor readings detected by the Isolation Forest model.
Partitioned by `timestamp_utc`. Consumed by the dashboard and alerting layer.

| Column | Type | Nullable | Description |
|--------|------|----------|-------------|
| `id` | `BIGINT GENERATED ALWAYS AS IDENTITY` | NO | Auto-generated surrogate key |
| `machine_id` | `TEXT` | NO | Machine that produced the anomalous reading |
| `tag_id` | `TEXT` | NO | Sensor tag that was anomalous |
| `timestamp_utc` | `TIMESTAMPTZ` | NO | When the anomalous reading occurred (partition key) |
| `anomaly_score` | `DOUBLE PRECISION` | NO | Isolation Forest anomaly score (lower = more anomalous) |
| `raw_value` | `DOUBLE PRECISION` | NO | The actual sensor reading value |

**Indexes:**
- `idx_anomaly_machine_time` — `(machine_id, timestamp_utc DESC)`

**Migration:** `003_anomaly_events.py`

---

## 7. Derived Metrics

Calculated by the Analytics layer (Phase 3). These are computed on demand,
not stored as tables.

### OEE (Overall Equipment Effectiveness)

| Metric | Formula | Description |
|--------|---------|-------------|
| Planned Production Time | Shift duration − Σ(planned downtime) | Configurable via `oee_definitions.yaml` — can exclude scheduled maintenance, breaks, changeover |
| Run Time | Σ(time in 'running' state) | From `machine_state` tag in `raw_readings` |
| Availability | Run Time / Planned Production Time | Machine uptime ratio |
| Performance | (Ideal Cycle Time × Total Count) / Run Time | Speed efficiency vs nameplate capacity |
| Quality | Good Count / Total Count | First-pass yield |
| OEE | Availability × Performance × Quality | Overall effectiveness (0–1 scale) |

Computed per machine, per shift, and per line via `analytics.oee`.

### Energy Per Unit

| Metric | Formula | Description |
|--------|---------|-------------|
| Energy Per Unit | Total Energy (kWh) / Total Units Produced | Energy efficiency metric |
| Waste Flag | energy_per_unit trending ↑ without output ↑ | Flags inefficient machines |

Computed via `analytics.energy`.

## 8. Machine Learning Features

### Quality Prediction Model (LightGBM)

| Feature | Source Tag | Description |
|---------|-----------|-------------|
| `temperature` | `spindle_temperature` | Process temperature (°C) |
| `pressure` | `hydraulic_pressure` | Hydraulic pressure (bar) |
| `cycle_time` | `cycle_time` | Part cycle time (seconds) |
| `vibration` | `vibration_level` | Machine vibration (mm/s) |
| `machine_id` | metadata | Categorical — machine identifier |

**Target:** Binary defect prediction (0 = good, 1 = defect)
**⚠️ Status:** Trained on synthetic data. See `/docs/model-card-quality.md`.

### Anomaly Detection Model (Isolation Forest)

| Feature | Source | Description |
|---------|--------|-------------|
| Multi-variate sensor readings | `readings_1min_agg` | 1-minute averages for configured tags per machine |

**Threshold:** Configurable per machine via `anomaly_thresholds.yaml`.
**⚠️ Status:** See `/docs/model-card-anomaly.md`.
