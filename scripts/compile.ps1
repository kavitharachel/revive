# compile.ps1 -- Compile invoice.cob with GnuCOBOL
# Usage: .\scripts\compile.ps1 (run from revive/ root)

$TOOLS   = "C:\ProgramData\chocolatey\lib\gnucobol\tools"
$env:COB_CONFIG_DIR   = "$TOOLS\config"
$env:COB_COPY_DIR     = "$TOOLS\copy"
$env:COB_LIBRARY_PATH = "$TOOLS\lib"
$env:PATH             = "$TOOLS\bin;$env:PATH"

$cobc = "$TOOLS\bin\cobc.exe"

# Compile from inside cobol\ with RELATIVE names: cobc embeds the source path it is
# given into the binary, so an absolute path would leak the local user name.
Push-Location "$PSScriptRoot\..\cobol"
Write-Host "Compiling: cobol\invoice.cob"
& $cobc -x -o invoice.exe invoice.cob 2>&1
$rc = $LASTEXITCODE
Pop-Location
if ($rc -eq 0) {
    Write-Host "OK: cobol\invoice.exe"
} else {
    $LASTEXITCODE = $rc
    Write-Host "FAILED (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}
