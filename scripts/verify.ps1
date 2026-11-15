# verify.ps1 -- Run all three verification layers
# Layer 1: differential (pytest test_differential.py)
# Layer 2: property     (pytest test_property.py)
# Layer 3: mutation     (pytest test_mutation.py)
# Usage: .\scripts\verify.ps1 (run from revive/ root)

$root = "$PSScriptRoot\.."
Set-Location $root

Write-Host "=== Layer 1: Differential ===" -ForegroundColor Cyan
python -m pytest tests\test_differential.py -v 2>&1

Write-Host "`n=== Layer 2: Property ===" -ForegroundColor Cyan
python -m pytest tests\test_property.py -v 2>&1

Write-Host "`n=== Layer 3: Mutation ===" -ForegroundColor Cyan
python -m pytest tests\test_mutation.py -v 2>&1

Write-Host "`nDone." -ForegroundColor Green
