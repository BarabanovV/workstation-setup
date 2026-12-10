import ctypes as c
from pathlib import Path

import numpy as np


def clean(a, gentle=True):
    lib = c.CDLL(str(Path(__file__).with_name("noise.so")))
    lib.noise_new.restype = c.c_void_p
    lib.noise_process.argtypes = [
        c.c_void_p,
        c.c_void_p,
        c.c_void_p,
        c.c_ulong,
        c.c_int,
    ]
    lib.noise_process.restype = None
    lib.noise_free.argtypes = [c.c_void_p]
    lib.noise_free.restype = None
    h = lib.noise_new()
    if not h:
        raise MemoryError()
    try:
        x = np.pad(a.astype("f"), (0, 1440))
        y = np.empty_like(x)
        lib.noise_process(h, x.ctypes.data, y.ctypes.data, len(x), int(gentle))
        return y[1440:]
    finally:
        lib.noise_free(h)
