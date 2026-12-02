[CmdletBinding()]
param(
    [Parameter()]
    [ValidateNotNullOrEmpty()]
    [string] $Location = 'eastus',

    [Parameter()]
    [switch] $IncludeOptionalProviders
)

$ErrorActionPreference = 'Stop'

function Invoke-AzReadOnly {
    param(
        [Parameter(Mandatory)]
        [string[]] $Arguments,

        [Parameter()]
        [switch] $SuppressOutput
    )

    # Refuse every command except the read-only queries used by this checker.
    $verb = $Arguments[0..1] -join ' '
    $readOnlyVerbs = @('account show', 'provider show', 'account list-locations')
    if ($verb -notin $readOnlyVerbs) {
        throw 'Refusing a non-read-only Azure CLI operation.'
    }

    # Azure CLI errors can contain account, tenant, subscription, or resource
    # identifiers. The checker emits only sanitized status lines below.
    if ($SuppressOutput) {
        & az @Arguments 2>$null | Out-Null
    }
    else {
        & az @Arguments 2>$null
    }

    if ($LASTEXITCODE -ne 0) {
        throw 'Azure CLI command failed; details were intentionally redacted.'
    }
}

if (-not (Get-Command az -ErrorAction SilentlyContinue)) {
    Write-Output 'Azure CLI: unavailable'
    Write-Output 'Provider registration states: not checked'
    Write-Output 'Eligibility result: blocked until Azure CLI is installed and authenticated'
    exit 2
}

try {
    Invoke-AzReadOnly -Arguments @('account', 'show', '--query', 'state', '--output', 'tsv') | Out-Null
}
catch {
    Write-Output 'Azure CLI: available, authentication unavailable'
    Write-Output 'Provider registration states: not checked'
    Write-Output 'Eligibility result: blocked until an Azure session is authenticated'
    exit 2
}

$requiredProviders = @(
    'Microsoft.Compute',
    'Microsoft.Network',
    'Microsoft.Storage'
)

$optionalProviders = @(
    'Microsoft.Insights',
    'Microsoft.OperationalInsights',
    'Microsoft.KeyVault'
)

$providers = @($requiredProviders)
if ($IncludeOptionalProviders) {
    $providers += $optionalProviders
}

Write-Output 'Azure CLI: authenticated'
Write-Output ("Target location: {0}" -f $Location)
Write-Output 'Provider registration states:'

$missing = @()
foreach ($provider in $providers) {
    try {
        $state = (& az provider show --namespace $provider --query registrationState --output tsv 2>$null).Trim()
        if ([string]::IsNullOrWhiteSpace($state)) {
            $state = 'unknown'
        }
    }
    catch {
        $state = 'unknown'
    }

    # Only the provider namespace and public registration state are emitted.
    Write-Output ("  {0}: {1}" -f $provider,$state)
    if ($state -notin @('Registered', 'Registering')) {
        $missing += $provider
    }
}

try {
    $locationState = (& az account list-locations --query "[?name=='$Location'] | [0].name" --output tsv 2>$null).Trim()
    if ($locationState -eq $Location) {
        Write-Output 'Location lookup: available in subscription location list'
    }
    else {
        Write-Output 'Location lookup: not confirmed'
    }
}
catch {
    Write-Output 'Location lookup: not confirmed'
}

if ($missing.Count -gt 0) {
    Write-Output 'Registration action: not attempted; this checker is strictly read-only'
    Write-Output 'Eligibility result: provider registration requires separate review or completion'
    exit 3
}

Write-Output 'Registration action: not applicable; this checker is strictly read-only'
Write-Output 'Eligibility result: required providers are registered; continue with quota, VM image, isolation, and cost gates'
