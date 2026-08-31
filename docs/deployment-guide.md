# Deployment Guide

This guide outlines how to deploy the Smart Manufacturing Intelligence (SMI) platform in a production environment, moving beyond local `docker-compose` setups.

## 1. Production Architecture Overview

A production deployment typically uses Kubernetes (e.g., EKS, AKS, GKE, or on-premise K3s/RKE2) to ensure high availability, scalability, and secure secret management.

- **Edge / On-Premise:** The Connectivity Layer (OPC UA, Modbus, MQTT clients) and Redis buffer often run on-premise (e.g., on an industrial PC or edge server) to maintain a persistent connection to the PLCs even if internet connectivity drops.
- **Cloud / Data Center:** The Historian (TimescaleDB), API, and Analytics layers run in a robust cluster.
- **Alternative:** Entire stack deployed on-premise on a Kubernetes cluster in the plant's DMZ.

## 2. Secrets Management

Do **NOT** use `.env` files in production.

1. **Vault / Secret Manager:** Use a dedicated secrets manager like HashiCorp Vault, AWS Secrets Manager, Azure Key Vault, or Kubernetes Secrets (encrypted at rest).
2. **Required Secrets:**
   - `DATABASE_URL`: PostgreSQL connection string (including username and password).
   - `API_SECRET_KEY`: Used for securing API endpoints (JWT/Auth).
   - `OPC_UA_KEY_PATH`: Path/content for the OPC UA client private key (`client_key.pem`).
   - `MQTT_PASSWORD`: Password for the MQTT broker.
   - `MES_API_TOKEN`: Credentials for connecting to the plant MES.
3. **Injection:** Inject secrets at runtime using environment variables securely mapped from your Secrets Manager, or via CSI Secret Store volumes.

## 3. Network Access & IT/OT Firewall Review

The IT/OT firewall must be configured to allow the Connectivity Layer to communicate with the shop floor (OT network) and the upstream Historian Layer (IT/Cloud network).

### 3.1 OT Network Access (Southbound)
The Connectivity layer requires outbound access to the specific PLCs, SCADA systems, or brokers on the shop floor:
- **OPC UA:** TCP Port `4840` (default, may vary). Requires certificate-based authentication.
- **Modbus TCP:** TCP Port `502`.
- **MQTT:** TCP Port `8883` (MQTTS - TLS encrypted) or `1883` (unencrypted, not recommended).

### 3.2 IT/Cloud Network Access (Northbound)
- **Redis / Database:** The edge connectivity layer needs outbound access to the Redis queue (TCP `6379`, preferably over TLS/stunnel) or directly to TimescaleDB (TCP `5432`) if Redis is bypassed.
- **MES Integration:** The API/Historian layers need REST/HTTPS outbound access to the plant MES API (TCP `443`).

## 4. High Availability & Scaling

- **TimescaleDB:** Deploy in a Highly Available (HA) configuration using Patroni. Ensure SSD-backed persistent volumes.
- **API & Analytics:** Run multiple replicas of the FastAPI application behind an Ingress controller or Load Balancer. The analytics models are stateless and can scale horizontally.
- **Redis:** Deploy Redis Sentinel or a managed Redis service for automatic failover.

## 5. Storage and Backups
- Configure automated daily backups for TimescaleDB using tools like pgBackRest.
- Ensure the `raw_readings` hypertable has adequate storage capacity. A 30-day retention policy is enforced, but high-frequency data can still consume significant disk space. Monitor disk usage actively.
