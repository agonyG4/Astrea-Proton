# Typhon T0 — Native Wayland integration
Target: Astrea Proton / pinned Valve Wine and Typhon. No proprietary protocol needed.
Session observed: presentation v2, syncobj v1, dmabuf v6, fractional scale,
tearing-control, content-type, FIFO and commit-timing; color manager not advertised.
Extensions are capabilities, not evidence that NVIDIA WSI is using them.

## Candidate
- ASTREA_WAYLAND=1 requests Wayland first, X11 then mac fallback; does not persist
  registry settings. Explicit explorer driver parameter still wins. It intentionally
  takes precedence over the HKCU default graphics preference for this launch.
  Use a fresh Wine session; existing explorer/wineserver can retain driver selection.
- ASTREA_GAME_CONTENT=1 binds optional wp_content_type_manager_v1 and marks Wine
  xdg_toplevel roots GAME on their existing initial commit. Destroy role object
  before role clear commits; never touch Vulkan WSI child surfaces or duplicate
  their protocol objects. No per-frame work or extra commits.
- Explicit flags only: game content applies to all toplevels inheriting the flag,
  including possible game launchers. Do not set it globally or on non-game apps.
  Typhon retains focus, occlusion, VRR and scanout policy; hint is advisory.

Steam launch option for a selected game:
ASTREA_WAYLAND=1 ASTREA_GAME_CONTENT=1 %command%
Without variables, upstream behavior remains. Use XWayland if native is incompatible.

## Qualification
Patch stack and protocol generation checked; full Wine build and runtime pending.
Use fresh test prefixes or fully closed games; compare native/XWayland, game hint
off/on, fullscreen/windowed, alt-tab, overlays, mouse capture, resize, VRR and
scanout. Confirm logs/Wayland traces and actual presentation state separately
from latency measurements. Never force tearing, bypass fences, or promise scanout.
NVIDIA WSI owns per-buffer synchronization and presentation; audit its actual
traffic before adding presentation/explicit-sync logic. No HDR override.
