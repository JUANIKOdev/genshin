# EulerSave environment check (Windows side)
# Usage: powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1
# Note: ASCII only on purpose - Windows PowerShell 5.1 mis-parses UTF-8 without BOM.
$ErrorActionPreference = 'SilentlyContinue'

$rows = @()

function Add-Row([string]$item, [string]$status, [string]$detail) {
    $script:rows += [pscustomobject]@{ Item = $item; Status = $status; Detail = $detail }
}

# git
$git = Get-Command git
if ($git) {
    $v = (& git --version) 2>$null
    Add-Row 'git' 'PASS' $v
} else {
    Add-Row 'git' 'FAIL' 'not installed'
}

# python: skip Store stubs, allow EULERSAVE_PYTHON override
$pyCandidates = @()
if ($env:EULERSAVE_PYTHON) { $pyCandidates += $env:EULERSAVE_PYTHON }
$pyCandidates += @('python', 'python3')

$pyOk = $null
$pyVer = ''
foreach ($c in $pyCandidates) {
    if (-not $c) { continue }
    $cmd = Get-Command $c -ErrorAction SilentlyContinue
    if (-not $cmd) { continue }
    if ($cmd.Source -match 'WindowsApps') { continue }
    $out = (& $c -V 2>&1 | Out-String).Trim()
    if ($out -match 'Python 3\.') { $pyOk = $c; $pyVer = $out; break }
}
if (-not $pyOk) {
    $out = (& py -3 -V 2>&1 | Out-String).Trim()
    if ($out -match 'Python 3\.') { $pyOk = 'py -3'; $pyVer = $out }
}

if ($pyOk) {
    Add-Row 'python' 'PASS' "$pyVer ($pyOk)"
} else {
    Add-Row 'python' 'FAIL' 'no usable Python 3; set EULERSAVE_PYTHON to an interpreter path'
}

# local venv
$venvPy = Join-Path $PSScriptRoot '..\.venv\Scripts\python.exe'
if (Test-Path $venvPy) {
    Add-Row 'venv' 'PASS' (Resolve-Path $venvPy).Path
} else {
    Add-Row 'venv' 'WARN' 'missing, run: python -m venv .venv'
}

# WSL distro
$wslOut = (& wsl -l -q 2>$null | Out-String).Replace([char]0, '').Trim()
if ($LASTEXITCODE -eq 0 -and $wslOut) {
    Add-Row 'wsl distro' 'PASS' ($wslOut -replace '\s+', ', ')
} else {
    Add-Row 'wsl distro' 'WARN' 'none, run: wsl --install -d Ubuntu-24.04'
}

# QEMU (needed for power-loss tests)
$qemu = Get-Command qemu-system-x86_64
if ($qemu) {
    Add-Row 'qemu' 'PASS' $qemu.Source
} else {
    Add-Row 'qemu' 'WARN' 'not installed, required for power-loss tests'
}

# Git Bash
$bash = 'C:\Program Files\Git\bin\bash.exe'
if (Test-Path $bash) {
    Add-Row 'git bash' 'PASS' $bash
} else {
    Add-Row 'git bash' 'WARN' 'not found'
}

# disk
try {
    $d = [System.IO.DriveInfo]::new('C')
    $freeGb = [math]::Round($d.AvailableFreeSpace / 1GB, 1)
    if ($freeGb -ge 50) {
        Add-Row 'disk C:' 'PASS' "$freeGb GB free"
    } else {
        Add-Row 'disk C:' 'FAIL' "$freeGb GB free (need >= 50GB)"
    }
} catch {
    Add-Row 'disk C:' 'WARN' 'unavailable'
}

# outbound network to GitHub: DNS sinkhole check first, then TCP
try {
    $addrs = @([System.Net.Dns]::GetHostAddresses('github.com') | ForEach-Object { $_.IPAddressToString })
    if ($addrs.Count -eq 0) {
        Add-Row 'github' 'WARN' 'DNS resolution failed'
    } elseif ($addrs -contains '127.0.0.1' -or $addrs -contains '::1') {
        Add-Row 'github' 'WARN' 'DNS sinkholed to loopback; outbound blocked in this shell'
    } else {
        $client = [System.Net.Sockets.TcpClient]::new()
        $iar = $client.BeginConnect('github.com', 443, $null, $null)
        $ok = $iar.AsyncWaitHandle.WaitOne(3000)
        if ($ok -and $client.Connected) {
            Add-Row 'github' 'PASS' ('TCP reachable: ' + ($addrs -join ','))
        } else {
            Add-Row 'github' 'WARN' 'TCP unreachable'
        }
        $client.Close()
    }
} catch {
    Add-Row 'github' 'WARN' 'check failed'
}

$rows | Format-Table -AutoSize

$pass = @($rows | Where-Object { $_.Status -eq 'PASS' }).Count
$warn = @($rows | Where-Object { $_.Status -eq 'WARN' }).Count
$fail = @($rows | Where-Object { $_.Status -eq 'FAIL' }).Count
Write-Host ""
Write-Host ("PASS {0} / WARN {1} / FAIL {2}" -f $pass, $warn, $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
