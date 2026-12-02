[CmdletBinding()]
param(
    [ValidateSet("All", "Lint", "Coverage", "Build")]
    [string]$Suite = "All"
)

$ErrorActionPreference = "Stop"
$repositoryRoot = Split-Path -Parent $PSScriptRoot
$envPath = Join-Path $repositoryRoot ".env"
$envExamplePath = Join-Path $repositoryRoot ".env.example"

function Invoke-DockerCompose {
    param([string[]]$Arguments)

    & docker compose @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "docker compose $($Arguments -join ' ') failed with exit code $LASTEXITCODE."
    }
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

    $command = switch ($Suite) {
        "Lint"     { "npm run lint" }
        "Coverage" { "npm run test:coverage" }
        "Build"    { "npm run build" }
        default    { "npm run lint && npm run test:coverage && npm run build" }
    }

    Invoke-DockerCompose -Arguments @(
        "run", "--rm", "--build", "--no-deps",
        "frontend-test", "sh", "-c", $command
    )
} finally {
    Pop-Location
}
