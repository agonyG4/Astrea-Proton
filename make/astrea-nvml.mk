# Optional 64-bit Wine NVML bridge. Host driver remains authoritative.
ASTREA_NVML ?= 0
ifeq ($(ASTREA_NVML),1)
ifneq ($(TARGET_ARCH),x86_64)
$(error ASTREA_NVML requires an x86_64 build)
endif
ASTREA_NVML_SOURCE := $(SRCDIR)/nvidia-libs/wine-nvml
ifeq ($(wildcard $(ASTREA_NVML_SOURCE)/meson.build),)
$(error Initialize nvidia-libs/wine-nvml before enabling ASTREA_NVML)
endif

# Exclude generated outputs from incremental source synchronization.
NVML_GENERATED := --exclude=/src/nvml_620.70.06.h --exclude=/src/nvml_620.70.06.h.tmp --exclude=/src/nvml_620.70.06.i.h --exclude=/src/nvml.h --exclude=/src/nvml_private.h --exclude=/src/nvml.c --exclude=/src/nvml_unixlib.c --exclude=/src/nvml.spec
NVML_SO_SOURCE_ARGS := $(NVML_GENERATED)
NVML_DLL_SOURCE_ARGS := $(NVML_GENERATED)

define astrea-nvml-rules
$(1)_DEPENDS = wine
$(1)_HOST_DEPENDS = wine
$(eval $(call rules-source,$(2),$(ASTREA_NVML_SOURCE)))
$(eval $(call create-rules-common,$(2),$(1),x86_64,$(3)))

$$(OBJ)/.$(2)-post-source: $$(OBJ)/.$(2)-source
	cd "$$($(1)_SRC)/src" && if ! test -f nvml_620.70.06.h; then curl -fL --retry 3 -o nvml_620.70.06.h.tmp https://raw.githubusercontent.com/NVIDIA/nvidia-settings/620.70.06/src/nvml.h && mv nvml_620.70.06.h.tmp nvml_620.70.06.h; fi
	cd "$$($(1)_SRC)/src" && echo '2b404c6e6e22d0098031a15352d888a3ab92238cad9980e962907795662c4be7  nvml_620.70.06.h' | sha256sum -c -
	cd "$$($(1)_SRC)/src" && ./make_nvml 620.70.06
	touch $$@

$$(OBJ)/.$(2)-x86_64-configure: $$(OBJ)/.$(2)-post-source $$(OBJ)/.wine-x86_64-build
	PATH="$$(WINE_x86_64_DST)/bin:$$$$PATH" meson setup $$$$(if test -f "$$($(1)_x86_64_OBJ)/meson-private/coredata.dat"; then echo --wipe; fi) "$$($(1)_x86_64_OBJ)" "$$($(1)_SRC)" --prefix="$$($(1)_x86_64_DST)" --libdir=lib --buildtype=release --cross-file="$$($(1)_SRC)/$(4)"
	touch $$@

$$(OBJ)/.$(2)-x86_64-build:
	+PATH="$$(WINE_x86_64_DST)/bin:$$$$PATH" ninja -C "$$($(1)_x86_64_OBJ)" install
	touch $$@
endef

$(eval $(call astrea-nvml-rules,NVML_SO,nvml_so,unix,cross-wine64.txt))
$(eval $(call astrea-nvml-rules,NVML_DLL,nvml_dll,windows,cross-mingw64.txt))

$(DST_BASE)/LICENSE.wine-nvml: $(ASTREA_NVML_SOURCE)/LICENSE | $(DST_DIR)
	cp $< $@
default_pfx: nvml_so nvml_dll
all-dist: $(DST_BASE)/LICENSE.wine-nvml
endif
