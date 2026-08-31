"""Tests for the Modbus TCP client connector."""

from __future__ import annotations

import struct
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from connectivity.modbus_client import (
    ModbusConnector,
    _load_register_config,
    _register_count_for_type,
    decode_register_value,
)


class TestDecodeRegisterValue:
    """Test Modbus register value decoding."""

    def test_int16_positive(self) -> None:
        assert decode_register_value([100], "int16") == 100

    def test_int16_negative(self) -> None:
        """Values >= 32768 should be treated as negative (two's complement)."""
        # 65535 is -1 in signed int16
        assert decode_register_value([65535], "int16") == -1
        # 65536 - 100 = 65436 → -100
        assert decode_register_value([65436], "int16") == -100

    def test_int16_zero(self) -> None:
        assert decode_register_value([0], "int16") == 0

    def test_int32_positive(self) -> None:
        # 0x0001_0000 = 65536
        assert decode_register_value([1, 0], "int32") == 65536

    def test_int32_negative(self) -> None:
        # -1 in int32 = 0xFFFF_FFFF → [0xFFFF, 0xFFFF]
        assert decode_register_value([0xFFFF, 0xFFFF], "int32") == -1

    def test_int32_requires_two_registers(self) -> None:
        with pytest.raises(ValueError, match="int32 requires 2 registers"):
            decode_register_value([1], "int32")

    def test_float32(self) -> None:
        """Encode a known float and verify decode."""
        value = 42.5
        packed = struct.pack(">f", value)
        regs = list(struct.unpack(">HH", packed))
        result = decode_register_value(regs, "float32")
        assert abs(result - 42.5) < 0.001

    def test_float32_requires_two_registers(self) -> None:
        with pytest.raises(ValueError, match="float32 requires 2 registers"):
            decode_register_value([1], "float32")

    def test_unsupported_type_raises(self) -> None:
        with pytest.raises(ValueError, match="Unsupported data_type"):
            decode_register_value([1], "uint64")


class TestRegisterCountForType:
    """Test register count lookup by data type."""

    def test_int16_needs_one(self) -> None:
        assert _register_count_for_type("int16") == 1

    def test_int32_needs_two(self) -> None:
        assert _register_count_for_type("int32") == 2

    def test_float32_needs_two(self) -> None:
        assert _register_count_for_type("float32") == 2

    def test_unsupported_raises(self) -> None:
        with pytest.raises(ValueError):
            _register_count_for_type("string")


class TestLoadRegisterConfig:
    """Test YAML register config loading."""

    def test_missing_file(self) -> None:
        regs = _load_register_config("/nonexistent/path.yaml")
        assert regs == []

    def test_valid_config(self, tmp_path: MagicMock) -> None:
        config_file = tmp_path / "modbus_registers.yaml"
        config_file.write_text(
            "registers:\n"
            "  - address: 0\n"
            "    tag_id: 'motor_current'\n"
            "    data_type: 'int16'\n"
            "    unit: 'A'\n"
            "  - address: 10\n"
            "    tag_id: 'count'\n"
            "    data_type: 'int32'\n"
            "    unit: 'parts'\n"
        )
        regs = _load_register_config(str(config_file))
        assert len(regs) == 2
        assert regs[0]["tag_id"] == "motor_current"
        assert regs[1]["data_type"] == "int32"
