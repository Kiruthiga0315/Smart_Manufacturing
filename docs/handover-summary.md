# IT Handover Summary: Smart Manufacturing Intelligence (SMI)

**Version:** 1.0 (Phases 0-6)
**Intended Audience:** Plant IT / OT Network Administrators
**Support Contact:** [INSERT INTERNAL SUPPORT CONTACT / TICKET PORTAL HERE]

## 1. What This System Does

The SMI platform is an advanced analytics overlay for the shop floor. Its primary functions are to:
- **Collect Telemetry:** Passively listen to or poll machine sensors (temperature, pressure, vibration, counts) via OPC UA, Modbus TCP, and MQTT.
- **Calculate OEE Real-Time:** Compute Overall Equipment Effectiveness (Availability, Performance, Quality) and energy-per-unit.
- **Provide AI/ML Insights:** Use machine learning to flag potential anomalies in sensor patterns (Isolation Forest) and predict batch defect probabilities (LightGBM).
- **Visualize Data:** Serve a real-time web dashboard for plant operators to view these insights.

## 2. What This System DOES NOT Do

- **NO Machine Control:** This system **does not** write data back to PLCs, alter setpoints, or control equipment. It is strictly read-only.
- **NO MES System of Record:** While it reads from the MES to know what product is running, it does not replace the MES. It does not manage work orders, inventory, or billing.
- **NO Safety Functions:** The ML alerts and anomaly detections are for operational efficiency only. They do not replace physical safety limits, E-Stops, or native machine alarms.

## 3. What Data It Touches

1. **OT Network (Read-Only):**
   - Connects to PLCs/SCADA via OPC UA (Port 4840), Modbus TCP (Port 502), and MQTT (Port 1883/8883).
   - Collects strictly operational parameters (cycle times, temperatures, vibrations).
2. **MES / IT Network (Read-Only):**
   - Connects to the plant MES via HTTPS REST APIs to query the current active `shift`, `batch`, and `product`.
3. **Internal Storage:**
   - All collected data is stored internally in a self-contained PostgreSQL (TimescaleDB) database (`smi_db`).
   - High-frequency sensor data is automatically purged after 30 days.

## 4. Key Maintenance Tasks

- **Database Storage:** The system automatically drops data older than 30 days, but total disk usage on the database server should be monitored via standard IT infrastructure alerts.
- **Backups:** Only the PostgreSQL database requires backup. If the application nodes die, they can be re-spun up as they are entirely stateless.
- **Documentation:** For deep-dives into troubleshooting, architecture, or scaling, refer to `/docs/runbook.md`, `/docs/architecture.md`, and `/docs/deployment-guide.md`.
