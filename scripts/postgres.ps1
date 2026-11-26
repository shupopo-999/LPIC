param(
    [Parameter(Mandatory)]
    [ValidateSet('start', 'stop', 'status')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$install = Join-Path $env:LOCALAPPDATA 'LPIC\PostgreSQL'
$pgCtl = Join-Path $install '18.7\bin\pg_ctl.exe'
$data = Join-Path $install 'instance\data'
$log = Join-Path $install 'instance\postgres.log'

if ($Action -eq 'status') {
    & $pgCtl status -D $data
    exit $LASTEXITCODE
}

& $pgCtl status -D $data | Out-Null
$status = $LASTEXITCODE
if ($status -notin 0, 3) { exit $status }

if ($Action -eq 'start' -and $status -eq 3) {
    & $pgCtl start -w -D $data -l $log
    exit $LASTEXITCODE
}
if ($Action -eq 'stop' -and $status -eq 0) {
    & $pgCtl stop -w -D $data -m fast
    exit $LASTEXITCODE
}
exit 0
