# compile.ps1 -- Compile invoice.cob with GnuCOBOL
# Usage: .\scripts\compile.ps1 (run from revive/ root)

$TOOLS   = "C:\ProgramData\chocolatey\lib\gnucobol\tools"
$env:COB_CONFIG_DIR   = "$TOOLS\config"
$env:COB_COPY_DIR     = "$TOOLS\copy"
$env:COB_LIBRARY_PATH = "$TOOLS\lib"
$env:PATH             = "$TOOLS\bin;$env:PATH"

$cobc = "$TOOLS\bin\cobc.exe"
$src  = "$PSScriptRoot\..\cobol\invoice.cob"
$out  = "$PSScriptRoot\..\cobol\invoice.exe"

Write-Host "Compiling: $src"
& $cobc -x -o $out $src 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "OK: $out"
} else {
    Write-Host "FAILED (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}
