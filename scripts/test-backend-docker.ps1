[CmdletBinding()]
param(
    [ValidateSet("All", "Mock", "Mongo", "ApiMongo")]
    [string]$Suite = "All",
    [switch]$ResetMongo
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$backendPath = Join-Path $repositoryRoot "backend"
$envPath = Join-Path $repositoryRoot ".env"
$envExamplePath = Join-Path $repositoryRoot ".env.example"

function Invoke-DockerCompose {
    param([string[]]$Arguments)

    & docker compose @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE."
    }
}

function Get-DotEnvValues {
    param([string[]]$Lines)

    $values = @{}
    foreach ($line in $Lines) {
        if ($line -match '^\s*(?<key>[A-Za-z_][A-Za-z0-9_]*)\s*=\s*(?<value>.*)\s*$') {
            $value = $Matches.value.Trim()
            if ($value.Length -ge 2 -and (
                ($value.StartsWith('"') -and $value.EndsWith('"')) -or
                ($value.StartsWith("'") -and $value.EndsWith("'"))
            )) {
                $value = $value.Substring(1, $value.Length - 2)
            }
            $values[$Matches.key] = $value
        }
    }
    return $values
}

function Set-DotEnvValue {
    param(
        [string[]]$Lines,
        [string]$Name,
        [string]$Value
    )

    $result = @()
    $pattern = '^\s*{0}\s*=' -f [regex]::Escape($Name)
    $found = $false
    foreach ($line in $Lines) {
        if ($line -match $pattern) {
            $result += "$Name=$Value"
            $found = $true
        } else {
            $result += $line
        }
    }
    if (-not $found) {
        $result += "$Name=$Value"
    }
    return ,$result
}

function New-LocalMongoPassword {
    $alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    $random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $bytes = New-Object byte[] 48
        $random.GetBytes($bytes)
        $characters = foreach ($byte in $bytes) {
            $alphabet[[int]$byte % $alphabet.Length]
        }
        return -join $characters
    } finally {
        $random.Dispose()
    }
}

if ($ResetMongo -and $Suite -eq "Mock") {
    throw "-ResetMongo is unnecessary for the Mock suite. Choose Mongo, ApiMongo, or All."
}

Push-Location $repositoryRoot
try {
    if (-not (Test-Path -LiteralPath $envPath)) {
        if (-not (Test-Path -LiteralPath $envExamplePath)) {
            throw "Neither .env nor .env.example exists at the repository root."
        }
        Copy-Item -LiteralPath $envExamplePath -Destination $envPath
        Write-Host "Created .env from .env.example."
    }

    $envLines = @(Get-Content -LiteralPath $envPath)
    if ($ResetMongo) {
        Write-Warning "This removes the Compose MongoDB volume and all data stored in it."
        if ((Read-Host "Type RESET to continue") -cne "RESET") {
            throw "MongoDB reset cancelled."
        }

        Invoke-DockerCompose -Arguments @("down", "-v")

        $currentValues = Get-DotEnvValues -Lines $envLines
        $username = $currentValues["MONGO_ROOT_USERNAME"]
        if ([string]::IsNullOrWhiteSpace($username)) {
            $username = "hotel_admin"
            $envLines = Set-DotEnvValue -Lines $envLines -Name "MONGO_ROOT_USERNAME" -Value $username
        }
        $envLines = Set-DotEnvValue -Lines $envLines -Name "MONGO_ROOT_PASSWORD" -Value (New-LocalMongoPassword)
        $envLines = Set-DotEnvValue -Lines $envLines -Name "MONGO_DB" -Value "hoteltrivago_test"
        [System.IO.File]::WriteAllLines($envPath, $envLines, [System.Text.UTF8Encoding]::new($false))
        Write-Host "Updated local MongoDB credentials and set MONGO_DB=hoteltrivago_test. Password value was not displayed."
    }

    $envLines = @(Get-Content -LiteralPath $envPath)
    $envValues = Get-DotEnvValues -Lines $envLines
    $username = $envValues["MONGO_ROOT_USERNAME"]
    $password = $envValues["MONGO_ROOT_PASSWORD"]
    if ([string]::IsNullOrWhiteSpace($username) -or [string]::IsNullOrWhiteSpace($password)) {
        throw "Set MONGO_ROOT_USERNAME and MONGO_ROOT_PASSWORD in .env first."
    }

    $needsMongo = $Suite -ne "Mock"
    if ($needsMongo) {
        $database = $envValues["MONGO_DB"]
        if ($password -match '^replace_with_') {
            throw "MONGO_ROOT_PASSWORD is still a placeholder. Use -ResetMongo or set it in .env."
        }
        if ($database -notmatch '_(dev|test)$') {
            throw "Mongo test runs require MONGO_DB to end in _dev or _test. Use -ResetMongo or update .env."
        }
    }

    $testPath = "tests"
    $pytestOptions = @("--cov=src", "--cov-report=term-missing")
    $environmentNames = @()
    if ($Suite -eq "Mock") {
        $pytestOptions += "--ignore=tests/db/test_mongodb.py"
    } elseif ($Suite -eq "Mongo") {
        $testPath = "tests/db"
        $environmentNames = @("MONGO_TEST_URI")
    } elseif ($Suite -eq "ApiMongo") {
        $testPath = "tests/api"
        $environmentNames = @("API_TEST_MONGO_URI")
    } else {
        $environmentNames = @("MONGO_TEST_URI", "API_TEST_MONGO_URI")
    }

    $composeEnvironmentNames = @("MONGO_ROOT_USERNAME", "MONGO_ROOT_PASSWORD", "MONGO_DB")
    $allEnvironmentNames = @($composeEnvironmentNames + $environmentNames | Select-Object -Unique)
    $previousEnvironment = @{}
    foreach ($name in $allEnvironmentNames) {
        $previousEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, "Process")
    }

    try {
        foreach ($name in $composeEnvironmentNames) {
            if ($envValues.ContainsKey($name)) {
                [Environment]::SetEnvironmentVariable($name, $envValues[$name], "Process")
            }
        }
        if ($needsMongo) {
            $encodedUsername = [uri]::EscapeDataString($username)
            $encodedPassword = [uri]::EscapeDataString($password)
            $mongoUri = "mongodb://${encodedUsername}:${encodedPassword}@mongodb:27017/?authSource=admin"
            foreach ($name in $environmentNames) {
                [Environment]::SetEnvironmentVariable($name, $mongoUri, "Process")
            }
            Invoke-DockerCompose -Arguments @("up", "-d", "mongodb")
        }

        $testCommand = "pip install --no-cache-dir -r requirements-test.txt && python -m pytest $testPath $($pytestOptions -join ' ')"
        $composeArguments = @("run", "--build", "--rm", "--user", "root")
        if (-not $needsMongo) {
            $composeArguments += "--no-deps"
        }
        $composeArguments += @("-e", "AUTO_SETUP_DB=0")
        foreach ($name in $environmentNames) {
            $composeArguments += @("-e", $name)
        }
        $composeArguments += @("-v", "${backendPath}:/app", "backend", "sh", "-c", $testCommand)
        Invoke-DockerCompose -Arguments $composeArguments
    } finally {
        foreach ($name in $allEnvironmentNames) {
            [Environment]::SetEnvironmentVariable($name, $previousEnvironment[$name], "Process")
        }
    }
} finally {
    Pop-Location
}
