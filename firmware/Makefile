# Monolith MCU firmware: CC2340R5MODA (U301), CC2340R53 on the
# LP-EM-CC2340R53 LaunchPad for bring-up. Run from Git Bash with gmake.
#
#   make                  build for the LaunchPad (BOARD=launchpad)
#   make BOARD=devboard   build for the dev board pin map (never built; P0 template)
#   make flash            flash over the XDS110 with DSLite (add BOARD=... too)
#   make BOARD=p0 PD_LOAD=check   TPS25751A loader, read-only check of 0x20 / 0x21
#   make BOARD=p0 PD_LOAD=write   TPS25751A loader: patch, write and verify both EEPROMs
#   make BOARD=p0 NO_I2C=1        gauge-work build: never opens I2C, SDA/SCL stay inputs
#   make BOARD=p0 I2C_SCAN=1      adds the once-a-second I2C scan (bench without a host adapter)
#   make gui              open the pin/peripheral config in the SysConfig GUI
#   make clean
#
# Layout follows TI's SDK example makefiles: SysConfig generates the driver
# config, the CCFG and the linker includes into build/<board>/syscfg.

-include tools.mak
ifeq ($(SDK),)
    $(error tools.mak missing: copy tools.mak.example to tools.mak and set the paths)
endif

BOARD   ?= launchpad
NAME    := batterybank_$(BOARD)
BUILD   := build/$(BOARD)
GEN     := $(BUILD)/syscfg
SYSCFG  := boards/$(BOARD).syscfg

# P0 is flashed over J301 with target-supplied power, never with the LaunchPad
# .ccxml (that one has the probe drive 3.3 V into the board's 3V3 rail).
ifeq ($(BOARD),p0)
    CCXML := targets/p0_cc2340r53_xds110_target_power.ccxml
endif

# Short commit hash for the banner, "+" when the tree has uncommitted changes
GIT_HASH := $(shell git rev-parse --short HEAD 2>/dev/null)$(shell git diff --quiet HEAD -- . 2>/dev/null || echo +)

CC      := "$(TICLANG_ARMCOMPILER)/bin/tiarmclang"
OBJCOPY := "$(TICLANG_ARMCOMPILER)/bin/tiarmobjcopy"
CRCTOOL := "$(SDK)/tools/common/crc_tool/crc_tool"
SYSCFG_CMD := "$(SYSCONFIG_TOOL)" --compiler ticlang --product "$(SDK)/.metadata/product.json"

# Ask SysConfig which files it will generate (TI does the same at parse time)
SYSCFG_FILES := $(shell $(SYSCFG_CMD) --listGeneratedFiles --listReferencedFiles --output $(GEN) $(SYSCFG))
SYSCFG_C_FILES   := $(filter %.c,$(SYSCFG_FILES))
SYSCFG_H_FILES   := $(filter %.h,$(SYSCFG_FILES))
SYSCFG_OPT_FILES := $(filter %.opt,$(SYSCFG_FILES))

APP_SRCS := $(wildcard app/*.c)

# TPS25751A EEPROM loader (app/tps25751_load.c): links the P0 bundle. Builds
# with it go to their own folder so a normal build never carries the loader.
PD_DIR := pd-config/tps25751a
ifneq ($(PD_LOAD),)
    ifeq ($(filter $(PD_LOAD),check write),)
        $(error PD_LOAD must be check or write)
    endif
    BUILD    := build/$(BOARD)-pd$(PD_LOAD)
    NAME     := batterybank_$(BOARD)_pd$(PD_LOAD)
    APP_SRCS += $(wildcard $(PD_DIR)/config_*_fullFlash.c) $(wildcard $(PD_DIR)/config_*_lowRegion.c)
    EXTRA_CFLAGS += -DPD_LOAD $(if $(filter write,$(PD_LOAD)),-DPD_LOAD_WRITE)
endif

# Gauge-work build: the CC2340 never touches the I2C/SMBus wires, so an EV2400 on
# J302 is the only master (2026-12-20: the polling build hung the EV2400 at 2 A).
ifneq ($(NO_I2C),)
    ifneq ($(PD_LOAD)$(I2C_SCAN),)
        $(error NO_I2C cannot be combined with PD_LOAD or I2C_SCAN)
    endif
    BUILD    := build/$(BOARD)-noi2c
    NAME     := batterybank_$(BOARD)_noi2c
    EXTRA_CFLAGS += -DBRINGUP_NO_I2C
endif
# The once-a-second scan of every address is opt-in: firmware that shares the bus
# with a host adapter (EV2400, BQStudio) must not poll it.
ifneq ($(I2C_SCAN),)
    BUILD    := $(BUILD)-scan
    NAME     := $(NAME)_scan
    EXTRA_CFLAGS += -DBRINGUP_I2C_SCAN
endif

OBJS := $(addprefix $(BUILD)/,$(notdir $(APP_SRCS:.c=.obj))) \
        $(addprefix $(BUILD)/,$(notdir $(SYSCFG_C_FILES:.c=.obj)))

CFLAGS := -mcpu=cortex-m0plus -march=thumbv6m -mfloat-abi=soft -mthumb \
          -Oz -gdwarf-3 -Wall -std=c11 \
          -I app -I $(GEN) -DBOARD_NAME='"$(BOARD)"' -DBOARD_$(BOARD) \
          -DGIT_HASH='"$(GIT_HASH)"' \
          $(addprefix @,$(SYSCFG_OPT_FILES)) \
          -I "$(SDK)/source" \
          -I "$(SDK)/kernel/nortos" \
          -I "$(SDK)/kernel/nortos/posix" \
          -I "$(SDK)/source/ti/posix/ticlang" \
          -DDeviceFamily_CC23X0R5 \
          $(EXTRA_CFLAGS)

LFLAGS := -Wl,-i"$(SDK)/source" -Wl,-i"$(SDK)/kernel/nortos" -Wl,-i$(GEN) \
          -Wl,-l,ti_utils_build_linker.cmd.genlibs \
          -Wl,-l,"$(SDK)/source/ti/boards/lpf3/lpf3_nortos.cmd" \
          -Wl,-m,$(BUILD)/$(NAME).map -Wl,--rom_model -Wl,--warn_sections \
          -Wl,--reread_libs -L"$(TICLANG_ARMCOMPILER)/lib" -llibc.a

.PHONY: all flash gui clean

all: $(BUILD)/$(NAME).out $(BUILD)/$(NAME).hex

$(SYSCFG_C_FILES) $(SYSCFG_H_FILES) $(SYSCFG_OPT_FILES) &: $(SYSCFG)
	@echo "SysConfig: $<"
	@$(SYSCFG_CMD) --output $(GEN) $<

$(BUILD)/%.obj: app/%.c $(SYSCFG_H_FILES) $(SYSCFG_OPT_FILES) | $(BUILD)
	@echo "CC  $<"
	@$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/%.obj: $(PD_DIR)/%.c | $(BUILD)
	@echo "CC  $<"
	@$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/%.obj: $(GEN)/%.c $(SYSCFG_H_FILES) $(SYSCFG_OPT_FILES) | $(BUILD)
	@echo "CC  $<"
	@$(CC) $(CFLAGS) -c $< -o $@

$(BUILD)/$(NAME).out: $(OBJS)
	@echo "LD  $@"
	@$(CC) $(CFLAGS) $(OBJS) $(LFLAGS) -o $@
	@# CCFG and image CRCs: the linker leaves them 0, TI's crc_tool fills them
	@# in (as the SDK example makefiles do). Without this the flash verify fails.
	@$(CRCTOOL) patch-image --elf $@ --symbol-prefix ti_utils_build_GenMap_sym_CRC --output $@

$(BUILD)/$(NAME).hex: $(BUILD)/$(NAME).out
	@$(OBJCOPY) -O ihex $< $@

$(BUILD):
	@mkdir -p $@

flash: $(BUILD)/$(NAME).out
	"$(DSLITE)" flash -c $(CCXML) -f $<

# Open the board's .syscfg in the SysConfig GUI (pins, peripherals, CCFG).
# Save there, then run make: the build regenerates from the saved file.
gui:
	cmd //c start "" "$(subst /,\,$(dir $(SYSCONFIG_TOOL)))sysconfig_gui.bat" \
	    --product "$(subst /,\,$(SDK))\.metadata\product.json" \
	    --compiler ticlang "$(subst /,\,$(abspath $(SYSCFG)))"

clean:
	rm -rf build
