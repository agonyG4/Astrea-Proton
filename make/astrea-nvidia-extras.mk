# Optional, isolated Winelib relays; do not replace Wine's stock nvcuda.
ASTREA_NVIDIA_EXTRAS ?= 0
ifeq ($(ASTREA_NVIDIA_EXTRAS),1)
ifneq ($(TARGET_ARCH),x86_64)
$(error ASTREA_NVIDIA_EXTRAS requires x86_64)
endif
ifneq ($(ASTREA_NVML),1)
$(error Enable ASTREA_NVML=1 alongside ASTREA_NVIDIA_EXTRAS)
endif
ASTREA_NVIDIA_MODULES := nvcuda nvenc wine-nvoptix
$(foreach m,$(ASTREA_NVIDIA_MODULES),$(if $(wildcard $(SRCDIR)/nvidia-libs/$(m)/meson.build),,$(error Initialize nvidia-libs/$(m))))

# Keep fake PE and Winelib pairs in a distinct package path. Runtime loading
# must be explicit until the compatibility and prefix lifecycle tests pass.
# Refresh Wine headers in the staging tree, not the submodule.
$(foreach m,$(ASTREA_NVIDIA_MODULES),$(eval $(call toupper,astrea-$(m))_SOURCE_ARGS := --exclude=/include/wine/))
define astrea-nvidia-relay
$(eval $(call rules-source,astrea-$(1),$(SRCDIR)/nvidia-libs/$(1)))
$$(OBJ)/.astrea-$(1)-post-source: $$(OBJ)/.astrea-$(1)-source $$(OBJ)/.wine-wine-requests
	@set -e; mkdir -p "$$(OBJ)/src-astrea-$(1)/include/wine"; \
	for f in "$$(SRCDIR)/nvidia-libs/$(1)/include/wine/"*; do \
		test -f "$$$$f" || continue; \
		name=$$$$(basename "$$$$f"); \
		if test -f "$$(WINE_SRC)/include/wine/$$$$name"; then \
			cp "$$(WINE_SRC)/include/wine/$$$$name" "$$(OBJ)/src-astrea-$(1)/include/wine/$$$$name"; \
		else cp "$$$$f" "$$(OBJ)/src-astrea-$(1)/include/wine/$$$$name"; fi; \
	done
	touch $$@

$$(OBJ)/.astrea-$(1)-configure: $$(OBJ)/.astrea-$(1)-post-source $$(OBJ)/.wine-x86_64-build
	mkdir -p "$$(OBJ)/obj-astrea-$(1)"
	PATH="$$(WINE_x86_64_DST)/bin:$$$$PATH" meson setup $$$$(if test -f "$$(OBJ)/obj-astrea-$(1)/meson-private/coredata.dat"; then echo --wipe; fi) "$$(OBJ)/obj-astrea-$(1)" "$$(OBJ)/src-astrea-$(1)" --prefix="$$(OBJ)/dst-astrea-$(1)" --libdir=lib --buildtype=release --cross-file="$$(OBJ)/src-astrea-$(1)/build-wine64.txt" -Dfakedll=true
	touch $$@

$$(OBJ)/.astrea-$(1)-build: $$(OBJ)/.astrea-$(1)-configure
	+PATH="$$(WINE_x86_64_DST)/bin:$$$$PATH" ninja -C "$$(OBJ)/obj-astrea-$(1)" install
	touch $$@

$$(OBJ)/.astrea-$(1)-dist: $$(OBJ)/.astrea-$(1)-build | $$(DST_DIR)
	install -d "$$(DST_LIBDIR)/astrea-nvidia/$(1)" "$$(DST_BASE)/licenses/$(1)"
	cp -a "$$(OBJ)/dst-astrea-$(1)/lib/wine" "$$(DST_LIBDIR)/astrea-nvidia/$(1)/"
	$(foreach f,$(2),cp "$$(SRCDIR)/nvidia-libs/$(1)/$(f)" "$$(DST_BASE)/licenses/$(1)/" &&) true
	touch $$@

all-dist: $$(OBJ)/.astrea-$(1)-dist
endef

$(eval $(call astrea-nvidia-relay,nvcuda,LICENSE.md))
$(eval $(call astrea-nvidia-relay,nvenc,LICENSE.md))
$(eval $(call astrea-nvidia-relay,wine-nvoptix,LICENSE COPYING.LIB AUTHORS))
endif
