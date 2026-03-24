# Azure Infrastructure Deployment for PodForge
# Run this script after logging in with: az login

param(
    [string]$ResourceGroup = "rg-podforge",
    [string]$Location = "westeurope",
    [string]$AppName = "podforge-app",
    [string]$SpeechName = "podforge-speech",
    [string]$StorageName = "podforgestorage",
    [string]$AppServicePlan = "podforge-plan"
)

$ErrorActionPreference = "Stop"

Write-Host "========================================" -ForegroundColor Cyan
Write-Host " PodForge Infrastructure Deployment" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# 1. Resource Group
Write-Host "[1/5] Creating Resource Group: $ResourceGroup..." -ForegroundColor Yellow
az group create --name $ResourceGroup --location $Location --output none
Write-Host "  ✓ Resource Group created" -ForegroundColor Green

# 2. Azure AI Speech Service
Write-Host "[2/5] Creating Speech Service: $SpeechName..." -ForegroundColor Yellow
az cognitiveservices account create `
    --name $SpeechName `
    --resource-group $ResourceGroup `
    --kind SpeechServices `
    --sku S0 `
    --location $Location `
    --output none `
    --yes
$speechKey = az cognitiveservices account keys list `
    --name $SpeechName `
    --resource-group $ResourceGroup `
    --query "key1" -o tsv
Write-Host "  ✓ Speech Service created" -ForegroundColor Green

# 3. Storage Account + Container
Write-Host "[3/5] Creating Storage Account: $StorageName..." -ForegroundColor Yellow
az storage account create `
    --name $StorageName `
    --resource-group $ResourceGroup `
    --location $Location `
    --sku Standard_LRS `
    --output none

$storageConnStr = az storage account show-connection-string `
    --name $StorageName `
    --resource-group $ResourceGroup `
    --query "connectionString" -o tsv

az storage container create `
    --name podcasts `
    --connection-string $storageConnStr `
    --output none
Write-Host "  ✓ Storage Account + 'podcasts' container created" -ForegroundColor Green

# 4. App Service Plan + Web App
Write-Host "[4/5] Creating App Service: $AppName..." -ForegroundColor Yellow
az appservice plan create `
    --name $AppServicePlan `
    --resource-group $ResourceGroup `
    --sku B1 `
    --is-linux `
    --output none

az webapp create `
    --name $AppName `
    --resource-group $ResourceGroup `
    --plan $AppServicePlan `
    --runtime "PYTHON:3.11" `
    --output none

# Configure app settings
az webapp config appsettings set `
    --name $AppName `
    --resource-group $ResourceGroup `
    --settings `
        AZURE_SPEECH_KEY="$speechKey" `
        AZURE_SPEECH_REGION="$Location" `
        AZURE_STORAGE_CONNECTION_STRING="$storageConnStr" `
        SCM_DO_BUILD_DURING_DEPLOYMENT="true" `
    --output none

# Set startup command
az webapp config set `
    --name $AppName `
    --resource-group $ResourceGroup `
    --startup-file "gunicorn app.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000" `
    --output none
Write-Host "  ✓ App Service created and configured" -ForegroundColor Green

# 5. Entra ID App Registration
Write-Host "[5/5] Creating Entra ID App Registration..." -ForegroundColor Yellow
$appUrl = "https://${AppName}.azurewebsites.net"
$entraApp = az ad app create `
    --display-name "PodForge" `
    --web-redirect-uris "$appUrl/" "$appUrl/auth/callback" "http://localhost:8000/" "http://localhost:8000/auth/callback" `
    --sign-in-audience AzureADMyOrg `
    --query "{clientId: appId, objectId: id}" -o json | ConvertFrom-Json

$clientId = $entraApp.clientId

# Add API scope
az ad app update --id $clientId `
    --identifier-uris "api://$clientId"

# Set client ID in app settings
az webapp config appsettings set `
    --name $AppName `
    --resource-group $ResourceGroup `
    --settings `
        AZURE_CLIENT_ID="$clientId" `
        AZURE_TENANT_ID="$(az account show --query tenantId -o tsv)" `
    --output none
Write-Host "  ✓ Entra ID App Registration created" -ForegroundColor Green

# Summary
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host " Deployment Complete!" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "Resources created:" -ForegroundColor White
Write-Host "  Resource Group:  $ResourceGroup" 
Write-Host "  Speech Service:  $SpeechName"
Write-Host "  Storage Account: $StorageName"
Write-Host "  App Service:     $AppName"
Write-Host "  App URL:         $appUrl"
Write-Host "  Client ID:       $clientId"
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Yellow
Write-Host "  1. Update .env with the values above"
Write-Host "  2. Run: az webapp up --name $AppName --resource-group $ResourceGroup"
Write-Host ""
