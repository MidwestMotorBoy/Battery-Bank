# BLE builds, with the tool paths from ../tools.mak. Run from Git Bash in
# firmware/.
#
# Monolith pack firmware for P0 (monolith/, see monolith/README.md):
#
#   gmake -C ble monolith          build monolith/freertos/ticlang/monolith_ble.out
#   gmake -C ble monolith-flash    flash it to P0 over J301 (target-power .ccxml)
#   gmake -C ble monolith-clean
#
# TI's basic_ble example (plan test T6), copied unchanged from the LPF3 SDK
# into basic_ble/ and built with TI's own makefile, for the LaunchPad:
#
#   gmake -C ble          build basic_ble/freertos/ticlang/basic_ble.out
#   gmake -C ble flash    flash it over the XDS110
#   gmake -C ble gui      open basic_ble.syscfg in the SysConfig GUI
#   gmake -C ble clean

include ../tools.mak

TOOLS := SIMPLELINK_LOWPOWER_F3_SDK_INSTALL_DIR=$(SDK) \
         SYSCONFIG_TOOL=$(SYSCONFIG_TOOL) TICLANG_ARMCOMPILER=$(TICLANG_ARMCOMPILER) \
         CCS_INSTALL_ROOT=$(CCS)

TIDIR := basic_ble/freertos/ticlang
TIMAKE := $(MAKE) -C $(TIDIR) $(TOOLS)

MONODIR := monolith/freertos/ticlang
MONO_FW_BUILD := $(shell git rev-list --count HEAD 2>/dev/null || echo 0)
MONOMAKE := $(MAKE) -C $(MONODIR) $(TOOLS) MONO_FW_BUILD=$(MONO_FW_BUILD)

# P0 always flashes with the target-power configuration: the LaunchPad one
# drives 3.3 V into the board's rail. UniFlash's DSLite, as in ../README.md.
P0_CCXML  := targets/p0_cc2340r53_xds110_target_power.ccxml
P0_DSLITE := C:/ti/uniflash_9.7.0/deskdb/content/TICloudAgent/win/ccs_base/DebugServer/bin/DSLite.exe

.PHONY: all flash gui clean monolith monolith-flash monolith-clean
all:
	$(TIMAKE) -j8

flash: all
	"$(DSLITE)" load -c ../$(CCXML) -f $(TIDIR)/basic_ble.out

gui:
	cmd //c start "" "$(subst /,\,$(dir $(SYSCONFIG_TOOL)))sysconfig_gui.bat" \
	    --product "$(subst /,\,$(SDK))\.metadata\product.json" \
	    --compiler ticlang "$(subst /,\,$(abspath basic_ble/freertos/basic_ble.syscfg))"

clean:
	$(TIMAKE) clean

monolith:
	$(MONOMAKE) -j8

monolith-flash: monolith
	"$(P0_DSLITE)" load -c ../$(P0_CCXML) -f $(MONODIR)/monolith_ble.out

monolith-clean:
	$(MONOMAKE) clean
