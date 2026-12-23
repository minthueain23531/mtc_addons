param(
    [Parameter(Mandatory = $true)]
    [ValidateRange(1, [int]::MaxValue)]
    [int]$PoId,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [int[]]$PickingIds,

    [Parameter(Mandatory = $true)]
    [ValidateNotNullOrEmpty()]
    [string]$Database,

    [switch]$Execute,

    [string]$PythonPath = 'D:\Odoo\v18\.venv\Scripts\python.exe',
    [string]$OdooBinPath = 'D:\Odoo\v18\odoo18e_standard_july14\odoo-bin',
    [string]$ConfigPath = 'D:\Odoo\v18\conf\mtc.conf'
)

$ErrorActionPreference = 'Stop'
$ScriptDirectory = Split-Path -Parent $MyInvocation.MyCommand.Path
$MigrationScript = Join-Path $ScriptDirectory 'consolidate_old_resupplies.py'

foreach ($RequiredPath in @($PythonPath, $OdooBinPath, $ConfigPath, $MigrationScript)) {
    if (-not (Test-Path -LiteralPath $RequiredPath -PathType Leaf)) {
        throw "Required file does not exist: $RequiredPath"
    }
}

if ($PickingIds.Count -lt 2) {
    throw 'At least two PickingIds are required.'
}

if (($PickingIds | Select-Object -Unique).Count -ne $PickingIds.Count) {
    throw 'PickingIds contains duplicate IDs.'
}

$env:RESUPPLY_PO_ID = $PoId.ToString()
$env:RESUPPLY_PICKING_IDS = $PickingIds -join ','

if ($Execute) {
    $env:RESUPPLY_EXECUTE = '1'
    Write-Host 'Mode: EXECUTE' -ForegroundColor Red
} else {
    Remove-Item Env:RESUPPLY_EXECUTE -ErrorAction SilentlyContinue
    Write-Host 'Mode: DRY RUN (no database changes)' -ForegroundColor Yellow
}

Write-Host "PO ID: $PoId"
Write-Host "Picking IDs: $($PickingIds -join ', ')"
Write-Host "Database: $Database"

try {
    Get-Content -LiteralPath $MigrationScript -Raw |
        & $PythonPath $OdooBinPath shell `
            -c $ConfigPath `
            -d $Database `
            --no-http

    if ($LASTEXITCODE -ne 0) {
        throw "Odoo shell exited with code $LASTEXITCODE."
    }
} finally {
    Remove-Item Env:RESUPPLY_PO_ID -ErrorAction SilentlyContinue
    Remove-Item Env:RESUPPLY_PICKING_IDS -ErrorAction SilentlyContinue
    Remove-Item Env:RESUPPLY_EXECUTE -ErrorAction SilentlyContinue
}
