# -*- coding: utf-8 -*-
"""Test whether libusb + UsbDk can see / open the MTK Preloader (22d9:0006).

Run this first, then trigger `adb reboot edl` (or plug the powered-off phone).
Read-only: enumerates, opens, prints endpoints, closes. No transfer.
"""
import sys, time, ctypes
import usb.core
import usb.backend.libusb1

DLL = r"D:\dev_root\PHJ110\tools\mtkclient\mtkclient\Windows\libusb-1.0.dll"
TARGET = (0x22D9, 0x0006)
USBDK_OPTION = 1


def backend(use_usbdk: bool):
    be = usb.backend.libusb1.get_backend(find_library=lambda x: DLL)
    if be is None:
        print("backend=None (dll not loaded)")
        return None
    be.lib.libusb_set_option.argtypes = [ctypes.c_void_p, ctypes.c_int]
    rc = be.lib.libusb_set_option(be.ctx, USBDK_OPTION if use_usbdk else 0)
    print(f"usbdk={use_usbdk} set_option rc={rc}")
    return be


def dump(be, label):
    try:
        devs = list(usb.core.find(find_all=True, backend=be))
    except Exception as e:
        print(f"[{label}] enumerate error: {e}")
        return False
    hits = [d for d in devs if (d.idVendor, d.idProduct) == TARGET]
    print(f"[{label}] {len(devs)} device(s), target hits={len(hits)}")
    for d in hits:
        print(f"  found {d.idVendor:04x}:{d.idProduct:04x} class={d.bDeviceClass:#04x} bus={d.bus} addr={d.address}")
        try:
            cfg = d.get_active_configuration()
            print(f"  config ok, interfaces={cfg.bNumInterfaces}")
            for itf in cfg:
                print(f"    itf {itf.bInterfaceNumber} class={itf.bInterfaceClass:#04x} "
                      f"sub={itf.bInterfaceSubClass:#04x} proto={itf.bInterfaceProtocol:#04x}")
        except Exception as e:
            print(f"  config error: {e}")
        try:
            dev = usb.core.find(idVendor=TARGET[0], idProduct=TARGET[1], backend=be)
            if dev is not None:
                try:
                    dev.set_configuration()
                except Exception as e:
                    print(f"  set_configuration: {e}")
                print("  open OK")
        except Exception as e:
            print(f"  open error: {e}")
        return True
    return False


def main():
    be_dk = backend(True)
    be_no = backend(False)
    for i in range(60):
        if be_dk is not None and dump(be_dk, "usbdk"):
            print("RESULT: usbdk sees target")
            return 0
        if i % 5 == 0:
            print(f"waiting... {i}s")
        time.sleep(1)
    print("RESULT: target never seen")
    return 1


if __name__ == "__main__":
    sys.exit(main())
