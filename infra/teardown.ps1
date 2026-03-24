# PodForge - Azure Infrastructure Teardown
# Removes all Azure resources created by deploy.ps1

param(
    [string]$ResourceGroup = "rg-podforge",
    [switch]$Force
)

$ErrorActionPreference = "Stop"

if (-not $Force) {
    $confirm = Read-Host "This will DELETE all resources in '$ResourceGroup'. Type 'yes' to confirm"
    if ($confirm -ne "yes") {
        Write-Host "Cancelled." -ForegroundColor Yellow
        exit 0
    }
}

Write-Host "Removing Entra ID App Registration..." -ForegroundColor Yellow
$apps = az ad app list --display-name "PodForge" --query "[].appId" -o tsv
foreach ($appId in $apps) {
    az ad app delete --id $appId
    Write-Host "  ✓ Deleted app: $appId" -ForegroundColor Green
}

Write-Host "Deleting Resource Group: $ResourceGroup..." -ForegroundColor Yellow
az group delete --name $ResourceGroup --yes --no-wait
Write-Host "  ✓ Resource group deletion initiated (runs in background)" -ForegroundColor Green
Write-Host ""
Write-Host "Teardown complete." -ForegroundColor Cyan
