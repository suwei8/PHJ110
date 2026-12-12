#!/usr/bin/env python3
"""usb_diag.py -- loop mtkclient's cdc.connect() and print full tracebacks.

Used to find exactly where the 'USB enumeration error: [Errno None] Other
error' comes from during Android->Preloader transitions.
"""
import logging
import time
import traceback

from mtkclient.config.mtk_config import MtkConfig
from mtkclient.Library.mtk_class import Mtk

config = MtkConfig(loglevel=logging.INFO)
mtk = Mtk(config=config, loglevel=logging.INFO)
cdc = mtk.port.cdc
print(f"cdc class={type(cdc).__name__} backend={getattr(cdc, 'backend', None)}", flush=True)

start = time.time()
i = 0
while time.time() - start < 50:
    i += 1
    try:
        r = cdc.connect()
        print(f"[{i}] t={time.time()-start:5.1f}s connect->{r} "
              f"vid={getattr(cdc, 'vid', None)} pid={getattr(cdc, 'pid', None)} "
              f"iface={getattr(cdc, 'interface', None)}", flush=True)
        if r:
            break
    except Exception as e:
        print(f"[{i}] t={time.time()-start:5.1f}s EXCEPTION {e!r}", flush=True)
        traceback.print_exc()
    time.sleep(0.3)
print("== diag done", flush=True)
