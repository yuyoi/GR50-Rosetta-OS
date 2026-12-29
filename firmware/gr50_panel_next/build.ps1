# Builds gr50_panel_next into firmware\build_next. PC only: this script has no upload. Put the result in the box by hand at http://gr50.local/update
# First: python -I tools\sim\make_presets.py   (makes presets.h from your own OS dump; not needed again unless the OS tones change)
$env:PATH = "C:\Windows\System32\WindowsPowerShell\v1.0;" + $env:PATH
$fqbn = "esp32:esp32:esp32s3:FlashSize=16M,PSRAM=opi,PartitionScheme=custom,CDCOnBoot=cdc,LoopCore=0,EventsCore=0"
$out = Join-Path $PSScriptRoot "..\build_next"
arduino-cli compile -b $fqbn --warnings default --build-property upload.maximum_size=4194304 --build-property compiler.optimization_flags=-O2 --output-dir $out $PSScriptRoot
if ($LASTEXITCODE) { exit 1 }
