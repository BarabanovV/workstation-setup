import sys


def apply_ring():
    sys.path.insert(0, "/usr/lib/openkraken")
    from openkraken.backend.device import KrakenDevice

    device = KrakenDevice()
    try:
        if not device.connect():
            raise RuntimeError("Kraken connection failed")
        if device.product_id != 0x3014:
            raise RuntimeError("Unsupported Kraken controller")
        info = device.lighting_info
        if info is None or info.channel_count != 1 or info.accessories.get("ring") != [0x2a]:
            raise RuntimeError("Unsupported lighting layout")
        if not device.write_lighting_frame("ring", [(13, 9, 0)] * 40):
            raise RuntimeError("Kraken lighting write failed")
    finally:
        device.disconnect()
