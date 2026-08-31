# Runbook: Smart Manufacturing Intelligence

This document outlines troubleshooting steps for common operational issues.

## 1. PLC / OPC UA Connection Drops

**Symptoms:**
- The dashboard stops updating.
- `has_data` flags return `false` on API responses.
- `connectivity` container logs show timeout errors or "reconnecting...".

**Troubleshooting Steps:**
1. **Verify Physical/Network Connectivity:** Ensure the plant floor network is reachable from the connectivity layer host. Ping the PLC IP address.
2. **Check Port Availability:** Verify the OPC UA port (usually 4840) or Modbus port (502) is open and not blocked by a new IT/OT firewall rule.
3. **Verify Certificates:** For OPC UA, ensure the client certificate (`client_key.pem`) is not expired and is still trusted by the OPC UA server (PLC/SCADA).
4. **Restart Connectivity Pod:** If the connection is stuck in a zombie state, restart the specific connectivity client service.
5. **Check Redis Queue:** If the connectivity layer is up but data isn't showing, check if Redis is accepting connections and if the `Historian` ingestion service is consuming the pub/sub topic.

## 2. Anomaly Detection Rate Spikes Unexpectedly

**Symptoms:**
- Dashboard shows a massive flood of anomaly events.
- Operators complain about alert fatigue.

**Troubleshooting Steps:**
1. **Determine the Scope:** Is it one machine, one sensor, or the whole plant?
   - *Whole plant/line:* Likely a systemic issue (e.g., power fluctuation, ambient temperature spike) or a bad model deployment.
   - *Single machine/sensor:* The sensor might be faulty or drifting.
2. **Review the Model Baseline:** Has the machine undergone maintenance or a tooling change recently? The Isolation Forest model relies on recent history. A sudden mechanical change will look like an anomaly until the model retrains on the new baseline.
3. **Adjust Thresholds:** If the process is stable but alerts are too noisy, adjust the threshold in `analytics/config/anomaly_thresholds.yaml` (default is -0.1) and restart the API layer. 
4. **Force Retraining:** Ensure the daily retraining job ran successfully. If a new baseline is established, trigger a manual retraining of the anomaly model for that machine.

## 3. Quality Prediction Model Divergence (Concept Drift)

**Symptoms:**
- The quality prediction model's real-world precision or recall (verified during physical inspection) diverges significantly from its validation metrics.
- High false positives (scraping good parts) or false negatives (shipping defective parts).

**Troubleshooting Steps:**
1. **Verify Data Integrity:** Ensure the telemetry data feeding the model (temperature, pressure, vibration, cycle time) hasn't changed its engineering units (e.g., someone changed a sensor from Celsius to Fahrenheit).
2. **Check for Concept Drift:** Has the manufacturing process changed? (e.g., new supplier material, different ambient conditions).
3. **Trigger Retraining:** 
   - Gather recent, accurately labeled inspection data from the MES or quality team.
   - Retrain the LightGBM model using the new dataset.
   - Compare the new validation metrics before deploying.
4. **Fallback:** If the model is severely degraded and cannot be immediately fixed, disable the predictive quality module for the affected machine to prevent operators from making bad decisions based on faulty predictions.

## 4. How to Check System Health End-to-End

**Troubleshooting Steps:**
1. **API Health Check:** Run `curl http://<api-host>:<port>/health`. It should return `{"status": "ok", "db": "connected"}`.
2. **Data Flow Check:** Query the `/oee` endpoint for the last 5 minutes. Ensure `has_data` is `true`. If `false`, data is not flowing from the PLC -> Redis -> TimescaleDB.
3. **Database Health:** Connect to TimescaleDB and check the latest timestamp in `raw_readings`: `SELECT MAX(timestamp_utc) FROM raw_readings;`. It should be within the last few seconds.
4. **Context Join Health:** Check the `_context_watermark` table: `SELECT * FROM _context_watermark;`. The `last_id` and `updated_at` should be advancing and recent, indicating that the background job is successfully joining telemetry with MES shift/batch data.
5. **Log Review:** Check the logs of the `FastAPI`, `Ingestion`, and `Connectivity` services for `ERROR` or `WARNING` level messages.
