# P1.5 — Native PipeWire audio experiment

Source: CachyOS/wine-cachyos 2f5e30a7f25bdfebfff2f224f9aec2787f1b559e, based on Valve Wine 9e1b158b072aa45e46e316b60cfac44dedeaed3b (687 commits ahead).
Scope: MMDevAPI and its audio drivers as a coherent ABI unit, PipeWire configure checks, and AudioEndpointBuilder service registration only. No unrelated Wine changes. The selected driver subtrees match the source revision exactly. Configure and wine.inf changes are intentionally filtered.

The SDK already contains both ELF architectures of PipeWire 1.4.2; Kaiser has PipeWire 1.6.12 with PulseAudio compatibility. This candidate includes native render/capture, realtime dispatch with RLIMIT_RTTIME guard, endpoint hotplug, disconnect recovery, WASAPI roles, and spatial-audio changes from the shared MMDevAPI subsystem. Steam Audio is not bundled or enabled by this patch; use WINE_SPATIAL_SOUND=0 for the first tests to isolate native audio from Astrea spatial processing. The driver preference changes to PipeWire when available; WINE_AUDIO_DRIVER=pulse allows explicit fallback. No change to host audio configuration.

Apply only after the reference build is finished, on clean pinned Wine:
    git -C wine apply --check ../patches/astrea/experimental/wine-pipewire-audio.patch
    git -C wine apply ../patches/astrea/experimental/wine-pipewire-audio.patch

Not yet compiled or runtime validated; do not combine with GE Wine media or Wayland patches until dependency and overlap checks. Verify generated configure, both architectures, Wine unixlib linkage and existing audio prefixes. Test default endpoint changes, capture, render, multi-channel and sample rate conversion, and daemon restart. Compare PipeWire vs PulseAudio at the same host graph quantum, device and workload using pw-top xruns, CPU usage and measured latency. Do not force a global quantum or RT priority. Keep HRTF separate from the performance result.
