docker compose exec -T timescaledb psql -U smi_user -d smi_db -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE pid <> pg_backend_pid();"
source .venv/bin/activate
python test_watermark_race_ts.py
