# Query-only adapter for Windows PowerShell 5.1 and PowerShell 7.
# Script parameter binding preserves quotes; only base64 crosses the native argv boundary.
[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$Datasource,
    [Parameter(Mandatory = $true)][ValidateSet('prometheus', 'loki')][string]$Kind,
    [Parameter(Mandatory = $true)][string]$From,
    [Parameter(Mandatory = $true)][string]$To,
    [Parameter(Mandatory = $true)][string]$Expr,
    [ValidateSet('range', 'instant')][string]$Mode,
    [ValidateSet('full', 'summary')][string]$Output,
    [string]$IntervalMs,
    [string]$RateIntervalMs
)

function Invoke-GrafanaPython {
    # In Windows PowerShell 5.1, redirected native stderr can terminate a pipeline under Stop.
    $ErrorActionPreference = 'Continue'
    $PSNativeCommandUseErrorActionPreference = $false
    & python @args 2>$null
}

$ErrorActionPreference = 'Stop'
try {
    $utf8 = [Text.UTF8Encoding]::new($false, $true)
    $encodedExpression = [Convert]::ToBase64String($utf8.GetBytes($Expr))
    $null = Invoke-GrafanaPython -I -S -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 14) else 1)'
    if ($LASTEXITCODE -ne 0) {
        Write-Output '{"ok":false,"error":"helper_launch_failed"}'
        exit 2
    }
    $helperPath = Join-Path $PSScriptRoot 'grafana_read.py'
    $helperArguments = @('-I', '-S', $helperPath, 'query', '--datasource', $Datasource,
        '--kind', $Kind, '--from', $From, '--to', $To, '--expr-base64', $encodedExpression)
    $optionalFlags = @{ Mode = '--mode'; Output = '--output'; IntervalMs = '--interval-ms'; RateIntervalMs = '--rate-interval-ms' }
    foreach ($name in @('Mode', 'Output', 'IntervalMs', 'RateIntervalMs')) {
        if ($PSBoundParameters.ContainsKey($name)) {
            $helperArguments += @($optionalFlags[$name], $PSBoundParameters[$name])
        }
    }
    $response = Invoke-GrafanaPython @helperArguments
    $code = $LASTEXITCODE
    if ($response -isnot [string] -or [string]::IsNullOrWhiteSpace($response)) {
        throw 'Expected one helper response'
    }
    Write-Output $response
    exit $code
}
catch {
    Write-Output '{"ok":false,"error":"helper_launch_failed"}'
    exit 2
}
