#Requires -Version 5.1
<#
.SYNOPSIS
Initialize or run the local API and re-login Worker with one private token.
.DESCRIPTION
Run Init once, then Api and Worker in separate terminals when ready to start.
Check validates Worker configuration without making network requests.
The existing backend/config.yaml, frontend/.env and login service settings are preserved.
#>
[CmdletBinding()]
param(
    [ValidateSet('Init', 'Check', 'Api', 'Worker')]
    [string]$Mode = 'Check',
    [ValidateRange(1, 65535)]
    [int]$ApiPort = 3000
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

if ([Environment]::OSVersion.Platform -ne [PlatformID]::Win32NT) {
    throw 'This helper requires Windows file permissions.'
}

$repoRoot = Split-Path -Parent $PSScriptRoot
$privateDirectory = Join-Path $PSScriptRoot '.local'
$tokenFile = Join-Path $privateDirectory 'reauth-worker.env'
$workerScript = Join-Path $PSScriptRoot 'openai_oauth_reauth_worker.py'
$currentSid = [Security.Principal.WindowsIdentity]::GetCurrent().User
$adminSid = [Security.Principal.SecurityIdentifier]::new('S-1-5-32-544')

function Set-PrivatePermissions([string]$Path, [bool]$Directory) {
    $item = Get-Item -LiteralPath $Path -Force
    if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) {
        throw 'The private token path must not be a symbolic link or junction.'
    }
    $acl = Get-Acl -LiteralPath $Path
    if ($Directory) {
        $inheritance = [Security.AccessControl.InheritanceFlags]'ContainerInherit, ObjectInherit'
    } else {
        $inheritance = [Security.AccessControl.InheritanceFlags]::None
    }
    $acl.SetOwner($currentSid)
    $acl.SetAccessRuleProtection($true, $false)
    # Preserve the SACL; updating it would require SeSecurityPrivilege.
    foreach ($rule in @($acl.GetAccessRules($true, $false, [Security.Principal.SecurityIdentifier]))) {
        [void]$acl.RemoveAccessRuleAll($rule)
    }
    foreach ($sid in @($currentSid, $adminSid)) {
        $rule = [Security.AccessControl.FileSystemAccessRule]::new(
            $sid, [Security.AccessControl.FileSystemRights]::FullControl,
            $inheritance, [Security.AccessControl.PropagationFlags]::None,
            [Security.AccessControl.AccessControlType]::Allow)
        $acl.AddAccessRule($rule)
    }
    if ($PSVersionTable.PSEdition -eq 'Core') {
        [IO.FileSystemAclExtensions]::SetAccessControl($item, $acl)
    } else {
        $item.SetAccessControl($acl)
    }
}

if ($Mode -eq 'Init') {
    if (-not (Test-Path -LiteralPath $privateDirectory)) {
        [void][IO.Directory]::CreateDirectory($privateDirectory)
    }
    Set-PrivatePermissions $privateDirectory $true
    if (-not (Test-Path -LiteralPath $tokenFile)) {
        $bytes = New-Object byte[] 32
        $rng = [Security.Cryptography.RandomNumberGenerator]::Create()
        try {
            $rng.GetBytes($bytes)
            $generatedToken = [BitConverter]::ToString($bytes).Replace('-', '').ToLowerInvariant()
            # The parent directory is already private before any secret is written.
            $stream = [IO.File]::Open($tokenFile, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None)
            try {
                $encoded = [Text.Encoding]::ASCII.GetBytes("OPENAI_REAUTH_WORKER_TOKEN=$generatedToken`r`n")
                $stream.Write($encoded, 0, $encoded.Length)
            } finally {
                $stream.Dispose()
                $generatedToken = $null
                $encoded = $null
            }
        } finally {
            $rng.Dispose()
            [Array]::Clear($bytes, 0, $bytes.Length)
        }
    }
}

if (-not (Test-Path -LiteralPath $tokenFile -PathType Leaf)) {
    throw 'Shared token not initialized. Run this script with -Mode Init first.'
}
Set-PrivatePermissions $privateDirectory $true
Set-PrivatePermissions $tokenFile $false
$tokenText = [IO.File]::ReadAllText($tokenFile)
$match = [regex]::Match($tokenText, '\AOPENAI_REAUTH_WORKER_TOKEN=([a-f0-9]{64})\r?\n?\z')
if (-not $match.Success) {
    throw 'The shared token file has an invalid format. Existing content was not replaced.'
}
$sharedToken = $match.Groups[1].Value
$tokenText = $null
$match = $null

if ($Mode -eq 'Init') {
    $sharedToken = $null
    Write-Host 'Shared token is ready; access is limited to the current user and Administrators. No service was started.'
    return
}

$environment = @{ OPENAI_REAUTH_WORKER_TOKEN = $sharedToken }
if ($Mode -eq 'Api') {
    $environment['SERVER_PORT'] = [string]$ApiPort
    $command = (Get-Command go -CommandType Application -ErrorAction Stop).Source
    $arguments = @('run', './cmd/server/')
    $workingDirectory = Join-Path $repoRoot 'backend'
} else {
    $environment['SUB2API_BASE_URL'] = "http://127.0.0.1:$ApiPort"
    $launcher = Get-Command py -CommandType Application -ErrorAction SilentlyContinue
    if ($launcher) {
        $command = $launcher.Source
        $arguments = @('-3', $workerScript)
    } else {
        $command = (Get-Command python -CommandType Application -ErrorAction Stop).Source
        $arguments = @($workerScript)
    }
    if ($Mode -eq 'Check') { $arguments += '--check' }
    $workingDirectory = $repoRoot
}

$savedEnvironment = @{}
try {
    foreach ($name in $environment.Keys) {
        $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
        [Environment]::SetEnvironmentVariable($name, $environment[$name], 'Process')
    }
    Push-Location -LiteralPath $workingDirectory
    try {
        & $command @arguments
        $commandExitCode = $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    foreach ($name in $savedEnvironment.Keys) {
        if ($null -eq $savedEnvironment[$name]) {
            Remove-Item -LiteralPath "Env:$name" -ErrorAction SilentlyContinue
        } else {
            [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name], 'Process')
        }
    }
    $sharedToken = $null
    $environment.Clear()
}
if ($commandExitCode -ne 0) {
    throw "The $Mode command exited with code $commandExitCode."
}
