# T1 — NVIDIA WSI / Typhon explicit-sync transport

Host probe 2026-12-13: RTX 3060 Ti, NVIDIA 620.85.02, running Typhon session.
Native Vulkan control, not Wine:
```sh
WAYLAND_DEBUG=client vkcube --wsi wayland --gpu_number 0 --c 120 --width 640 --height 480 --suppress_popups > /tmp/astrea-wsi.log 2>&1
python3 scripts/astrea-wsi-trace.py /tmp/astrea-wsi.log
```
Observed: exit 0, 1 sync surface, 6 timeline imports, 120 acquire and 120 release
point requests, 120 feedback requests, 114 presented events, 0 discarded events,
120 FIFO set barriers, 240 waits, 117 commit timestamps, 241 surface commits,
0 wl_display errors. Six requests had no terminal feedback observed before exit.
Counts alone neither prove fence signaling nor indicate dropped frames.
No FPS benchmark; build was running concurrently.

Wine's vulkan.c maps Win32 surface creation to vkCreateWaylandSurfaceKHR using
the host WSI and its own desynchronized client subsurface. Do not install another
syncobj, FIFO, timing or tearing object on that child: the driver owns them.
T0 game metadata is on the separate Wine-owned xdg root.

Typhon has explicit-sync capture in SurfaceTree transactions, eventfd acquire
readiness and frame-owned release machinery. Direct scanout has an owned
acquire-fence contract. Preserve these paths; avoid forcing signal or blocking
waits. Current protocol matrix calls syncobj partial; native smoke success is
not a full conformance test.

Next validation: patched Wine on fresh test session, trace actual Vulkan child
and root separately. Compare windowed/fullscreen, direct/composited, resize,
alt-tab and teardown. Correlate presentation feedback to KMS and release proof;
repeat with tracing disabled for latency. No Typhon source change justified
by the native probe. T1 native control passes; Wine qualification pending.
