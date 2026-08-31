"""Tests for the OPC UA client connector."""

from __future__ import annotations

from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from connectivity.config import ConnectivitySettings
from connectivity.opcua_client import OPCUAConnector, _load_tag_config, _ua_status_to_quality
from connectivity.models import QualityFlag
from connectivity.redis_bus import RedisBus


class TestUAStatusToQuality:
    """Test OPC UA StatusCode to QualityFlag mapping."""

    def test_none_returns_uncertain(self) -> None:
        assert _ua_status_to_quality(None) == QualityFlag.UNCERTAIN

    def test_good_status(self) -> None:
        status = MagicMock()
        status.is_good.return_value = True
        status.is_bad.return_value = False
        assert _ua_status_to_quality(status) == QualityFlag.GOOD

    def test_bad_status(self) -> None:
        status = MagicMock()
        status.is_good.return_value = False
        status.is_bad.return_value = True
        assert _ua_status_to_quality(status) == QualityFlag.BAD

    def test_uncertain_status(self) -> None:
        status = MagicMock()
        status.is_good.return_value = False
        status.is_bad.return_value = False
        assert _ua_status_to_quality(status) == QualityFlag.UNCERTAIN


class TestLoadTagConfig:
    """Test YAML tag config loading."""

    def test_load_missing_file(self) -> None:
        """Should return empty list when config file doesn't exist."""
        tags = _load_tag_config("/nonexistent/path.yaml")
        assert tags == []

    def test_load_valid_config(self, tmp_path: MagicMock) -> None:
        """Should load tags from a valid YAML file."""
        config_file = tmp_path / "opcua_tags.yaml"
        config_file.write_text(
            "tags:\n"
            "  - node_id: 'ns=2;i=1'\n"
            "    tag_id: 'temp'\n"
            "    unit: '°C'\n"
        )
        tags = _load_tag_config(str(config_file))
        assert len(tags) == 1
        assert tags[0]["tag_id"] == "temp"
        assert tags[0]["unit"] == "°C"


class TestOPCUAConnectorInit:
    """Test OPC UA connector initialization."""

    def test_anonymous_requires_flag(self) -> None:
        """Connector should be creatable with anonymous mode."""
        settings = ConnectivitySettings(
            opc_ua_endpoint="opc.tcp://localhost:4840",
            allow_anonymous_opcua=True,
            modbus_host="localhost",
        )
        redis_bus = MagicMock(spec=RedisBus)
        connector = OPCUAConnector(settings, redis_bus)
        assert connector is not None

    def test_certificate_mode_requires_paths(self) -> None:
        """When anonymous is disabled, cert/key paths must be provided."""
        settings = ConnectivitySettings(
            opc_ua_endpoint="opc.tcp://localhost:4840",
            allow_anonymous_opcua=False,
            opc_ua_cert_path="",
            opc_ua_key_path="",
            modbus_host="localhost",
        )
        redis_bus = MagicMock(spec=RedisBus)
        connector = OPCUAConnector(settings, redis_bus)
        # The error should occur when _create_client is called
        # (not during init, which is correct - fail fast on connect)
        assert connector is not None

    @pytest.mark.asyncio
    async def test_create_client_anonymous_raises_without_paths(self) -> None:
        """Non-anonymous mode without certs should raise ValueError."""
        settings = ConnectivitySettings(
            opc_ua_endpoint="opc.tcp://localhost:4840",
            allow_anonymous_opcua=False,
            opc_ua_cert_path="",
            opc_ua_key_path="",
            modbus_host="localhost",
        )
        redis_bus = MagicMock(spec=RedisBus)
        connector = OPCUAConnector(settings, redis_bus)

        with pytest.raises(ValueError, match="certificate and key paths are required"):
            await connector._create_client()
