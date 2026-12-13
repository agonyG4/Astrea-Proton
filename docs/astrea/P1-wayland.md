# P1.6 — Native Wayland integration candidates

Valve Wine base: 9e1b158b072aa45e46e316b60cfac44dedeaed3b.
EM source: GE e981725a5170b68a59b24cdc8360cd78e47960fb.
CachyOS app-id inspiration: f14a079a07a35e97c5f82d0bda02a167679faa83.

Selected: explicit parent-surface commit after pointer constraint updates, and validated numeric SteamAppId mapping to steam_app_<id> (preserving non-Steam process identities). Typhon has explicit tests and rules for these Steam app IDs. Both patches apply to the pinned Wine and compose with the audio candidate.

Current Typhon session advertises wp_presentation v2, wp_linux_drm_syncobj_manager_v1, dmabuf v6, tearing control, fractional scale, pointer warp and constraints, content type, decoration and activation. wp_color_manager_v1 is not advertised in this session despite implementation in source. Do not force HDR or infer support from color representation alone.

Most GE EM fixes target a substantially different Wine revision and require rebasing, including child-surface ownership, fullscreen, minimized state, HDR and output lifetime. Do not import the entire CachyOS Wayland tree without its win32u and Vulkan dependencies. Keep XWayland fallback.

After baseline, on clean pinned Wine, apply patches in numeric order from patches/astrea/experimental/wayland. Validate native session selection, Steam grouping, fullscreen/alt-tab, cursor lock/unlock, VRR, swapchain resize and direct scanout. Static application is not a runtime test. No default graphics-driver selection changed.
