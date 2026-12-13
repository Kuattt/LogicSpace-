param(
    [Parameter(Mandatory = $true)]
    [string] $WorkRoot
)

$ErrorActionPreference = 'Stop'
$version = '8.4.13'
$msiName = 'mysql-8.4.13-winx64.msi'
$sourceUrl = 'https://cdn.mysql.com/Downloads/MySQL-8.4/mysql-8.4.13-winx64.msi'
$expectedMsiSha256 = '5d568c5d6525a0297c20ea3293ec221973413026ed763503237b953d5de77c37'
$expectedPublisher = 'Oracle America, Inc.'
$expectedDlls = @{
    'libcrypto-3-x64.dll' = 'd51f2b081e5ac0f94c2bf15650a6b55cf48da1de8c313c9f90003d9ed08ccc9e'
    'libssl-3-x64.dll' = 'a2cb46897a5365a740c8f898bf1b9119ba23f01807ad0ba1efb69a9997b43ba0'
}

$root = [System.IO.Path]::GetFullPath($WorkRoot)
New-Item -ItemType Directory -Force -Path $root | Out-Null
$msiPath = Join-Path $root $msiName
$payload = Join-Path $root 'payload'
$bin = Join-Path $root 'bin'
New-Item -ItemType Directory -Force -Path $bin | Out-Null

Invoke-WebRequest -Uri $sourceUrl -OutFile $msiPath -MaximumRedirection 5
$msiHash = (Get-FileHash -LiteralPath $msiPath -Algorithm SHA256).Hash.ToLowerInvariant()
if ($msiHash -ne $expectedMsiSha256) {
    throw "MySQL MSI SHA-256 mismatch: $msiHash"
}

$signature = Get-AuthenticodeSignature -LiteralPath $msiPath
$signer = if ($signature.SignerCertificate) {
    $signature.SignerCertificate.GetNameInfo(
        [System.Security.Cryptography.X509Certificates.X509NameType]::SimpleName, $false)
} else { '' }
if ([string]$signature.Status -ne 'Valid') {
    throw "MySQL MSI Authenticode signature is not valid: $($signature.Status)"
}
if ($signer -ne $expectedPublisher) {
    throw "Unexpected MySQL MSI publisher: $signer"
}

if (Test-Path -LiteralPath $payload) {
    Remove-Item -LiteralPath $payload -Recurse -Force
}
New-Item -ItemType Directory -Force -Path $payload | Out-Null
$msiexec = Join-Path $env:SystemRoot 'System32\msiexec.exe'
$arguments = '/a "' + $msiPath + '" /qn TARGETDIR="' + $payload + '"'
$extract = Start-Process -FilePath $msiexec -ArgumentList $arguments -Wait -PassThru
if ($extract.ExitCode -ne 0) {
    throw "MySQL MSI administrative extraction failed with exit code $($extract.ExitCode)"
}

$fileRecords = @{}
foreach ($name in $expectedDlls.Keys) {
    $matches = @(Get-ChildItem -LiteralPath $payload -Recurse -File -Filter $name)
    if ($matches.Count -ne 1) {
        throw "Expected one $name in extracted MSI payload, found $($matches.Count)"
    }
    $source = $matches[0]
    $sourceHash = (Get-FileHash -LiteralPath $source.FullName -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($sourceHash -ne $expectedDlls[$name]) {
        throw "Extracted $name SHA-256 mismatch: $sourceHash"
    }
    $buildInput = Join-Path $bin $name
    Copy-Item -LiteralPath $source.FullName -Destination $buildInput -Force
    $buildInputHash = (Get-FileHash -LiteralPath $buildInput -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($buildInputHash -ne $expectedDlls[$name]) {
        throw "Pinned build input $name SHA-256 mismatch: $buildInputHash"
    }
    $fileRecords[$name] = @{
        sha256 = $sourceHash
        size = $source.Length
        source_relative_path = [System.IO.Path]::GetRelativePath($root, $source.FullName).Replace('\', '/')
        build_input_relative_path = "bin/$name"
    }
}

$record = @{
    format = 'logicspace-mysql-openssl-acquisition-v1'
    package = @{
        name = 'MySQL Community Server'
        version = $version
        architecture = 'x64'
        filename = $msiName
        source_url = $sourceUrl
        sha256 = $msiHash
        size = (Get-Item -LiteralPath $msiPath).Length
        stored_relative_path = $msiName
    }
    authenticode = @{
        status = [string]$signature.Status
        signer_simple_name = $signer
        subject = $signature.SignerCertificate.Subject
        thumbprint = $signature.SignerCertificate.Thumbprint
    }
    extraction = @{
        method = 'msiexec administrative extraction'
        exit_code = $extract.ExitCode
        files = $fileRecords
    }
}
$recordPath = Join-Path $root 'acquisition.json'
$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $recordPath -Encoding utf8
Write-Output "Verified MySQL $version MSI and extracted OpenSSL DLL inputs; record: $recordPath"
