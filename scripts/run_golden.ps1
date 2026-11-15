# run_golden.ps1 -- Compile and capture golden outputs for all scenarios
# Usage: .\scripts\run_golden.ps1 (run from revive/ root)

$TOOLS   = "C:\ProgramData\chocolatey\lib\gnucobol\tools"
$env:COB_CONFIG_DIR   = "$TOOLS\config"
$env:COB_COPY_DIR     = "$TOOLS\copy"
$env:COB_LIBRARY_PATH = "$TOOLS\lib"
$env:PATH             = "$TOOLS\bin;$env:PATH"

$root   = "$PSScriptRoot\.."
$cobc   = "$TOOLS\bin\cobc.exe"
$exe    = "$root\cobol\invoice.exe"
$src    = "$root\cobol\invoice.cob"

# Compile
Write-Host "Compiling..."
& $cobc -x -o $exe $src 2>&1
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Write-Host "Compiled OK."

foreach ($scenario in @('basic', 'edge', 'invalid')) {
    $inp = "$root\cobol\testdata\input_$scenario.dat"
    $out = "$root\golden\output_$scenario.txt"
    Copy-Item $inp "$root\cobol\input.dat" -Force
    Remove-Item "$root\cobol\output.txt" -ErrorAction SilentlyContinue
    Set-Location "$root\cobol"
    & $exe 2>&1
    if (Test-Path "$root\cobol\output.txt") {
        Copy-Item "$root\cobol\output.txt" $out -Force
        $lines = (Get-Content $out).Count
        Write-Host "[$scenario] $lines lines -> $out"
    } else {
        Write-Host "[$scenario] FAILED: output.txt not created"
    }
}
Set-Location $root
Write-Host "Done."
