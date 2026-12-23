param([int]$Port = 5000)

$ErrorActionPreference = 'Stop'
$configPath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'LawCourt-Gmail.dpapi'
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
try {
    $config = Get-Content -Raw -LiteralPath $configPath | ConvertFrom-Json
    $address = ConvertTo-SecureString -String $config.address
    $password = ConvertTo-SecureString -String $config.appPassword
    $env:LAWCOURT_GMAIL_ADDRESS = [Net.NetworkCredential]::new('', $address).Password.Trim()
    $env:LAWCOURT_GMAIL_APP_PASSWORD = [Net.NetworkCredential]::new('', $password).Password -replace '\s', ''
    if (!$env:LAWCOURT_GMAIL_ADDRESS -or $env:LAWCOURT_GMAIL_APP_PASSWORD.Length -ne 16) {
        throw 'Invalid mail configuration'
    }
} catch {
    Write-Error '이 Windows 계정에서 Gmail 설정을 읽지 못했습니다. 암호화 파일과 입력값을 확인해 주세요.'
    exit 1
}
try {
    $googlePath = Join-Path ([Environment]::GetFolderPath('LocalApplicationData')) 'LawCourt-Google.dpapi'
    if (Test-Path -LiteralPath $googlePath) {
        try {
            $google = Get-Content -Raw -LiteralPath $googlePath | ConvertFrom-Json
            $clientId = ConvertTo-SecureString -String $google.clientId
            $clientSecret = ConvertTo-SecureString -String $google.clientSecret
            $env:LAWCOURT_GOOGLE_CLIENT_ID = [Net.NetworkCredential]::new('', $clientId).Password.Trim()
            $env:LAWCOURT_GOOGLE_CLIENT_SECRET = [Net.NetworkCredential]::new('', $clientSecret).Password.Trim()
            if (!$env:LAWCOURT_GOOGLE_CLIENT_ID -or !$env:LAWCOURT_GOOGLE_CLIENT_SECRET) {
                throw 'Missing Google configuration'
            }
        } catch {
            Remove-Item Env:LAWCOURT_GOOGLE_CLIENT_ID,Env:LAWCOURT_GOOGLE_CLIENT_SECRET -ErrorAction SilentlyContinue
            Write-Warning '이 Windows 계정에서 Google 암호화 설정을 읽지 못했습니다.'
        }
    }
    $env:LAWCOURT_BASE_URL = "http://127.0.0.1:$Port"
    Push-Location -LiteralPath $PSScriptRoot
    try {
        & $python local_server.py --port $Port
        exit $LASTEXITCODE
    } finally {
        Pop-Location
    }
} finally {
    Remove-Item Env:LAWCOURT_GMAIL_ADDRESS,Env:LAWCOURT_GMAIL_APP_PASSWORD,Env:LAWCOURT_BASE_URL,Env:LAWCOURT_GOOGLE_CLIENT_ID,Env:LAWCOURT_GOOGLE_CLIENT_SECRET -ErrorAction SilentlyContinue
}
