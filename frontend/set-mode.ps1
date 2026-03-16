param([string]$mode="local")
if ($mode -eq "local") {
  Copy-Item -Path "public/config.local.json" -Destination "public/config.json" -Force
  Write-Host "Switched frontend to LOCAL mode."
} elseif ($mode -eq "aws") {
  if (-Not (Test-Path "public/config.aws.json")) {
    Write-Host "Create public/config.aws.json from public/config.aws.example.json and set apiBase."
    exit 1
  }
  Copy-Item -Path "public/config.aws.json" -Destination "public/config.json" -Force
  Write-Host "Switched frontend to AWS mode."
} else {
  Write-Host "Usage: .\set-mode.ps1 [local|aws]"
  exit 1
}
