$ErrorActionPreference = "Stop"

$RepoRoot = Split-Path -Parent $PSScriptRoot
$EnvFile = Join-Path $RepoRoot ".env"
$ExampleFile = Join-Path $RepoRoot ".env.example"

if (Test-Path -LiteralPath $EnvFile) {
    Write-Host ".env already exists; no changes were made."
    exit 0
}

function New-RandomBytes([int]$Length) {
    $Buffer = New-Object byte[] $Length
    $Generator = [Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $Generator.GetBytes($Buffer)
    } finally {
        $Generator.Dispose()
    }
    return ,$Buffer
}

function New-RandomHex([int]$Bytes) {
    $Buffer = New-RandomBytes $Bytes
    return [BitConverter]::ToString($Buffer).Replace("-", "").ToLowerInvariant()
}

function New-FernetKey {
    $Buffer = New-RandomBytes 32
    return [Convert]::ToBase64String($Buffer).Replace("+", "-").Replace("/", "_")
}

$Content = [IO.File]::ReadAllText($ExampleFile)
$Content = $Content.Replace("replace-with-a-random-database-password", (New-RandomHex 24))
$Content = $Content.Replace("replace-with-at-least-32-random-characters", (New-RandomHex 32))
$Content = $Content.Replace("replace-with-a-valid-fernet-key", (New-FernetKey))
$Content = $Content.Replace("replace-with-a-random-searxng-secret", (New-RandomHex 32))

[IO.File]::WriteAllText($EnvFile, $Content, (New-Object Text.UTF8Encoding $false))

if ($IsWindows -or $env:OS -eq "Windows_NT") {
    $Identity = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    $Acl = New-Object Security.AccessControl.FileSecurity
    $Acl.SetAccessRuleProtection($true, $false)
    $Rule = New-Object Security.AccessControl.FileSystemAccessRule(
        $Identity,
        "FullControl",
        "Allow"
    )
    $Acl.AddAccessRule($Rule)
    [IO.File]::SetAccessControl($EnvFile, $Acl)
} else {
    & chmod 600 $EnvFile
}

Write-Host "Created .env with owner-only permissions. Secret values were not printed."
