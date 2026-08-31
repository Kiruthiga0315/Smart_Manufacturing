"""OPC UA Simulator Server.

A lightweight OPC UA server that exposes simulated manufacturing sensor nodes
for local development and testing. Values change randomly on each cycle.

Usage:
    python -m connectivity.simulators.opcua_sim_server
"""

from __future__ import annotations

import asyncio
import random
import sys

from asyncua import Server, ua


async def main() -> None:
    """Start a simulated OPC UA server with manufacturing-like nodes."""
    server = Server()
    await server.init()

    server.set_endpoint("opc.tcp://0.0.0.0:4840/freeopcua/server/")
    server.set_server_name("SMI OPC UA Simulator")

    # Disable security for local dev simulator
    server.set_security_policy([ua.SecurityPolicyType.NoSecurity])

    # Register namespace
    uri = "urn:smi:opcua:simulator"
    idx = await server.register_namespace(uri)

    # Create objects node
    objects = server.nodes.objects
    machine = await objects.add_object(idx, "CNC_Machine_01")

    # Add simulated sensor nodes (matching opcua_tags.yaml)
    temp_node = await machine.add_variable(
        ua.NodeId(1001, idx), "SpindleTemperature", 45.0
    )
    pressure_node = await machine.add_variable(
        ua.NodeId(1002, idx), "HydraulicPressure", 120.0
    )
    rpm_node = await machine.add_variable(
        ua.NodeId(1003, idx), "SpindleRPM", 3500.0
    )
    vibration_node = await machine.add_variable(
        ua.NodeId(1004, idx), "VibrationLevel", 2.5
    )

    # Make writable (for subscription triggers)
    await temp_node.set_writable()
    await pressure_node.set_writable()
    await rpm_node.set_writable()
    await vibration_node.set_writable()

    print(f"OPC UA Simulator started on opc.tcp://0.0.0.0:4840")
    print(f"  Namespace index: {idx}")
    print(f"  Nodes: ns={idx};i=1 (temp), ns={idx};i=2 (pressure), "
          f"ns={idx};i=3 (rpm), ns={idx};i=4 (vibration)")

    async with server:
        while True:
            # Simulate changing values
            await temp_node.write_value(
                round(45.0 + random.uniform(-5, 10), 2)
            )
            await pressure_node.write_value(
                round(120.0 + random.uniform(-10, 15), 2)
            )
            await rpm_node.write_value(
                round(3500.0 + random.uniform(-200, 200), 1)
            )
            await vibration_node.write_value(
                round(2.5 + random.uniform(-0.5, 1.5), 3)
            )
            await asyncio.sleep(2)


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("OPC UA Simulator stopped.")
        sys.exit(0)
