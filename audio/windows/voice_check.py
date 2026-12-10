"""Display levels for one shared-mode SoloCast take. No recording is saved."""
import time

import numpy as np
import sounddevice as sd


def meter(stream, rate, seconds):
    values = []
    peak = 0
    for _ in range(seconds * 10):
        block, overflow = stream.read(rate // 10)
        if overflow:
            raise RuntimeError("Input overflow. Repeat after closing other recording applications.")
        values.append(float(np.sqrt(np.mean(block ** 2))))
        peak = max(peak, float(np.max(np.abs(block))))
    return 20 * np.log10(np.maximum([np.median(values), peak], 1e-7))


def main():
    matches = [(index, dev) for index, dev in enumerate(sd.query_devices())
               if "SoloCast" in dev["name"] and dev["max_input_channels"]
               and sd.query_hostapis(dev["hostapi"])["name"] == "Windows WASAPI"]
    if len(matches) != 1:
        raise SystemExit("Expected one active WASAPI SoloCast input")
    index, device = matches[0]
    rate = int(device["default_samplerate"])
    print(device["name"], rate, "Hz")
    input("Press Enter for a 20-second check or Ctrl+C to cancel. No audio files are created. ")
    for n in range(3, 0, -1):
        print(n, flush=True)
        time.sleep(1)
    results = []
    with sd.InputStream(device=index, channels=1, samplerate=rate, dtype="float32") as stream:
        for label, seconds in [("Silence", 3), ("Normal speech", 9),
                               ("Talk and type", 5), ("Speak a little louder", 3)]:
            print(f"{label} ({seconds} s)", flush=True)
            results.append((label, *meter(stream, rate, seconds)))
    for label, median, peak in results:
        print(f"{label}: median RMS {median:.1f}, peak {peak:.1f} dBFS")
    if max(row[2] for row in results) > -1:
        print("Little headroom. Reduce input gain and repeat.")


if __name__ == "__main__":
    main()
