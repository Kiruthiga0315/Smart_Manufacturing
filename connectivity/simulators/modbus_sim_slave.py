"""Modbus TCP Simulator Slave.

A lightweight Modbus TCP slave that exposes simulated manufacturing sensor
registers for local development and testing. Values change randomly on each cycle.

Usage:
    python -m connectivity.simulators.modbus_sim_slave
"""

from __future__ import annotations

import asyncio
import random
import struct
import sys

from pymodbus.datastore import (
    ModbusSequentialDataBlock,
    ModbusServerContext,
    ModbusSlaveContext,
)
from pymodbus.server import StartAsyncTcpServer


async def main() -> None:
    """Start a simulated Modbus TCP slave with manufacturing-like registers."""

    # Initialize holding registers (address 0-99)
    # Pre-fill with zeros
    initial_values = [0] * 100
    store = ModbusSlaveContext(
        hr=ModbusSequentialDataBlock(0, initial_values),
        zero_mode=True,
    )
    context = ModbusServerContext(slaves=store, single=True)

    print("Modbus TCP Simulator starting on 0.0.0.0:5020")
    print("  Register 0: motor_current (int16, A)")
    print("  Register 1: conveyor_speed (int16, m/min)")
    print("  Register 10-11: production_count (int32, parts)")
    print("  Register 20-21: coolant_temperature (float32, °C)")

    # Background task to update simulated values
    async def update_values() -> None:
        count = 0
        while True:
            hr = context[0x00].store["h"]

            # Register 0: motor_current (int16) — 10-50 A
            current = random.randint(10, 50)
            hr.setValues(0, [current])

            # Register 1: conveyor_speed (int16) — 5-25 m/min
            speed = random.randint(5, 25)
            hr.setValues(1, [speed])

            # Register 10-11: production_count (int32) — incrementing
            count += random.randint(1, 5)
            high_word = (count >> 16) & 0xFFFF
            low_word = count & 0xFFFF
            hr.setValues(10, [high_word, low_word])

            # Register 20-21: coolant_temperature (float32) — 20-40 °C
            temp = round(30.0 + random.uniform(-10, 10), 2)
            temp_bytes = struct.pack(">f", temp)
            temp_regs = struct.unpack(">HH", temp_bytes)
            hr.setValues(20, list(temp_regs))

            await asyncio.sleep(2)

    # Start updater in background
    asyncio.create_task(update_values())

    # Start the Modbus TCP server
    await StartAsyncTcpServer(
        context=context,
        address=("0.0.0.0", 5020),
    )


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("Modbus Simulator stopped.")
        sys.exit(0)
