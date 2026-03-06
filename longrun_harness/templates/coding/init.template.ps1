# LongRun initializer script (PowerShell)

Write-Host "[longrun:init] start environment bootstrap"
Write-Host "[longrun:init] current path: $(Get-Location)"

if (Test-Path ".\\requirements.txt") {
  Write-Host "[longrun:init] requirements.txt detected"
} else {
  Write-Host "[longrun:init] requirements.txt not found, skip dependency check"
}

Write-Host "[longrun:init] done"

