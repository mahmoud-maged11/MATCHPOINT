param(
    [string]$BaseUrl = 'http://127.0.0.1:5081',
    [string]$Path = '/api/v1/insights/overview'
)

$ErrorActionPreference = 'Stop'

function Get-RootCauseCode([string]$Text) {
    if ($Text -match '(?i)active release|release pointer') { return 'RELEASE_POINTER' }
    if ($Text -match '(?i)401|403|authentication|unauthorized|forbidden') { return 'CLICKHOUSE_AUTHORIZATION' }
    if ($Text -match '(?i)unknown table|unknown identifier|syntax error|illegal_column|unknown database') { return 'CLICKHOUSE_SQL' }
    if ($Text -match '(?i)json|deserialize|converter|JSON value|DateTime|Decimal') { return 'JSON_DTO_MAPPING' }
    if ($Text -match '(?i)connection|actively refused|name or service|host') { return 'CLICKHOUSE_CONNECTIVITY' }
    return 'UNCLASSIFIED_SERVER_ERROR'
}

try {
    try {
        $response = Invoke-WebRequest -UseBasicParsing -Uri ($BaseUrl + $Path) -TimeoutSec 20
        if ([int]$response.StatusCode -ne 200) {
            Write-Output ('HTTP_STATUS=' + [int]$response.StatusCode)
            Write-Output 'RESULT=FAILED'
            exit 1
        }
        $payload = $response.Content | ConvertFrom-Json
        $fields = @($payload.data.PSObject.Properties.Name)
        Write-Output ('HTTP_STATUS=' + [int]$response.StatusCode)
        Write-Output 'RESULT=SUCCESS'
        Write-Output ('DATA_FIELDS=' + ($fields -join ','))
        exit 0
    }
    catch {
        $httpResponse = $_.Exception.Response
        if ($null -eq $httpResponse) {
            Write-Output 'HTTP_STATUS=NO_RESPONSE'
            Write-Output 'ERROR_CODE=CLIENT_TRANSPORT'
            exit 1
        }
        $reader = New-Object IO.StreamReader($httpResponse.GetResponseStream())
        try { $body = $reader.ReadToEnd() } finally { $reader.Dispose() }
        $payload = $null
        try { $payload = $body | ConvertFrom-Json } catch { $payload = $null }
        $detail = ''
        if ($null -ne $payload) {
            if ($payload.detail) { $detail = [string]$payload.detail }
            elseif ($payload.error) { $detail = [string]$payload.error }
        }
        Write-Output ('HTTP_STATUS=' + [int]$httpResponse.StatusCode)
        Write-Output 'RESULT=FAILED'
        if ($null -ne $payload -and $payload.type) { Write-Output ('ERROR_TYPE=' + [string]$payload.type) }
        if ($null -ne $payload -and $payload.title) { Write-Output ('ERROR_TITLE=' + [string]$payload.title) }
        if ($null -ne $payload -and $payload.traceId) { Write-Output ('TRACE_ID_PRESENT=True') }
        Write-Output ('ERROR_CODE=' + (Get-RootCauseCode $detail))
        exit 1
    }
}
catch {
    Write-Output 'HTTP_STATUS=DIAGNOSTIC_FAILURE'
    Write-Output 'ERROR_CODE=DIAGNOSTIC_FAILURE'
    exit 1
}
