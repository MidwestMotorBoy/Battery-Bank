# First flash of a blank (or chip-erased) CC2340R5MODA on P0, over J301.
#
#   powershell -ExecutionPolicy Bypass -File firmware\tools\cc23_first_flash.ps1 [-Erase]
#
# Why this exists (2026-12-19, first P0): a fresh module boots into the ROM
# bootloader with debug closed, so DSLite's normal flash connects to the CPU,
# reports "Debugging is not allowed ... Flash loading is currently not
# supported", and stops. TI's flash library can still program over SACI
# (the SEC-AP mailbox) as long as the CPU is never connected, which CCS
# scripting allows: open the Cortex_M0P session, skip connect(), loadProgram().
# Once our image (CCFG: debug always allowed) is in, plain DSLite / gmake flash
# works again.
#
# CCS 21.0.1's own debug server can't talk to this probe (XDS110 firmware
# 3.0.0.45 > CCS's 3.0.0.43, error -707), so this runs CCS's scripting
# module against UniFlash 9.7.0's newer debug server. Scripting looks for
# <root>\ccs_base\cloudagent, which UniFlash lacks, so we build a root under
# %TEMP%: junctions to UniFlash's ccs_base folders plus a real copy of CCS's
# cloudagent (a junction makes the agent resolve back to CCS's debug server).
#
# -Erase first runs TI's CC23xx ChipErase GEL on CS_DAP_0 (main flash + CCFG).
# Needed when an old image's CCFG closed debug. The loader skips the CCFG user
# record on purpose, so a verify reports 0x4E020750 as 0xFF; that is expected.

param(
    [switch]$Erase,
    [string]$Image = "$PSScriptRoot\..\build\p0\batterybank_p0.out",
    [string]$Ccxml = "$PSScriptRoot\..\targets\p0_cc2340r53_xds110_target_power.ccxml",
    [string]$Uniflash = "C:\ti\uniflash_9.7.0\deskdb\content\TICloudAgent\win\ccs_base",
    [string]$Ccs = "C:\ti\ccs2101\ccs"
)
$ErrorActionPreference = "Stop"
$Image = (Resolve-Path $Image).Path
$Ccxml = (Resolve-Path $Ccxml).Path

$root = Join-Path $env:TEMP "cc23_uf_root"
$base = Join-Path $root "ccs_base"
if (-not (Test-Path "$base\cloudagent\node.exe")) {
    New-Item -ItemType Directory -Force $base | Out-Null
    Get-ChildItem $Uniflash -Directory | ForEach-Object {
        if (-not (Test-Path "$base\$($_.Name)")) { cmd /c mklink /J "$base\$($_.Name)" $_.FullName | Out-Null }
    }
    Get-ChildItem $Uniflash -File | ForEach-Object { Copy-Item $_.FullName $base }
    robocopy "$Ccs\ccs_base\cloudagent" "$base\cloudagent" /E /NFL /NDL /NJH /NJS /NP | Out-Null
}

$js = Join-Path $env:TEMP "cc23_first_flash.mjs"
@"
const ds = initScripting({ ccsRoot: "$($root -replace '\\','/')", timeout: 120000 });
ds.configure("$($Ccxml -replace '\\','/')");
const hex = v => "0x" + (Number(v) >>> 0).toString(16).toUpperCase().padStart(8, "0");
const dap = ds.openSession(/CS_DAP/i);
dap.target.connect();
const st = () => hex(dap.expressions.evaluate("'REG'::CFGAP_DEVICESTATUS"));
console.log("DEVICEID", hex(dap.expressions.evaluate("'REG'::CFGAP_DEVICEID")), "DEVICESTATUS", st());
if ($(if ($Erase) { 'true' } else { 'false' })) {
    console.log("ChipErase ->", dap.expressions.evaluate("ChipErase()"), "DEVICESTATUS", st());
}
const cpu = ds.openSession(/Cortex_M0P/);   // never connect(): debug is closed
try { cpu.flash.performOperation("BlankCheck"); } catch (e) { console.log("BlankCheck:", e.message); }
cpu.memory.loadProgram("$($Image -replace '\\','/')");
console.log("loaded; DEVICESTATUS", st(), "(bit 24 set and boot 0xC2 = app running, debug open)");
dap.target.disconnect();
ds.shutdown?.();
"@ | Set-Content -Encoding ascii $js

& "$base\cloudagent\node.exe" "$Ccs\scripting\launcher.mjs" $js
