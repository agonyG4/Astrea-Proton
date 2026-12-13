#!/usr/bin/env python3
"""Read-only DRM refresh counter qualification, outside the presentation hot path."""
import argparse
import ctypes as c
import json
import os
import time

class Resources(c.Structure):
    _fields_ = [
        ('count_fbs', c.c_int), ('fbs', c.POINTER(c.c_uint32)),
        ('count_crtcs', c.c_int), ('crtcs', c.POINTER(c.c_uint32)),
        ('count_connectors', c.c_int), ('connectors', c.POINTER(c.c_uint32)),
        ('count_encoders', c.c_int), ('encoders', c.POINTER(c.c_uint32)),
        ('min_width', c.c_uint32), ('max_width', c.c_uint32),
        ('min_height', c.c_uint32), ('max_height', c.c_uint32),
    ]

class VBlankRequest(c.Structure):
    _fields_ = [('type', c.c_int), ('sequence', c.c_uint), ('signal', c.c_ulong)]

class VBlankReply(c.Structure):
    _fields_ = [('type', c.c_int), ('sequence', c.c_uint),
                ('tval_sec', c.c_long), ('tval_usec', c.c_long)]

class VBlank(c.Union):
    _fields_ = [('request', VBlankRequest), ('reply', VBlankReply)]

def probe(device, samples):
    lib = c.CDLL('libdrm.so.2', use_errno=True)
    lib.drmModeGetResources.argtypes = [c.c_int]
    lib.drmModeGetResources.restype = c.POINTER(Resources)
    lib.drmModeFreeResources.argtypes = [c.POINTER(Resources)]
    lib.drmModeFreeResources.restype = None
    lib.drmCrtcGetSequence.argtypes = [c.c_int, c.c_uint32, c.POINTER(c.c_uint64), c.POINTER(c.c_uint64)]
    lib.drmCrtcGetSequence.restype = c.c_int
    lib.drmWaitVBlank.argtypes = [c.c_int, c.POINTER(VBlank)]
    lib.drmWaitVBlank.restype = c.c_int
    fd = os.open(device, os.O_RDONLY | os.O_CLOEXEC)
    try:
        res = lib.drmModeGetResources(fd)
        if not res:
            raise OSError(c.get_errno(), 'drmModeGetResources')
        try:
            ids = list(res.contents.crtcs[:res.contents.count_crtcs])
        finally:
            lib.drmModeFreeResources(res)
        results = []
        for index, crtc in enumerate(ids):
            modern, legacy = [], []
            for _ in range(samples):
                seq, ns = c.c_uint64(), c.c_uint64()
                c.set_errno(0)
                rc = lib.drmCrtcGetSequence(fd, crtc, c.byref(seq), c.byref(ns))
                modern.append({'rc': rc, 'errno': c.get_errno() if rc else 0,
                               'sequence': seq.value if rc == 0 else None,
                               'timestamp_ns': ns.value if rc == 0 else None})
                if index < 32:
                    blank = VBlank()
                    # Relative zero; no event, no modeset and no ownership change.
                    blank.request.type = 1 | (index << 1)
                    blank.request.sequence = 0
                    c.set_errno(0)
                    rc = lib.drmWaitVBlank(fd, c.byref(blank))
                    legacy.append({'rc': rc, 'errno': c.get_errno() if rc else 0,
                                   'sequence': blank.reply.sequence if rc == 0 else None,
                                   'timestamp_us': blank.reply.tval_sec * 1000000 + blank.reply.tval_usec if rc == 0 else None})
                time.sleep(.05)
            results.append({'crtc': crtc, 'index': index, 'get_sequence': modern, 'wait_vblank_relative_zero': legacy})
        return results
    finally:
        os.close(fd)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('device')
    parser.add_argument('--samples', type=int, default=4)
    args = parser.parse_args()
    if not 1 <= args.samples <= 20:
        parser.error('samples must be between 1 and 20')
    print(json.dumps(probe(args.device, args.samples), indent=2))

if __name__ == '__main__':
    main()
