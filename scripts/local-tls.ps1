#Requires -Version 7.0
# A checkout-local identity for HTTPS. Never install a trust root on the host.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$directory = Join-Path $root '.local/tls'
$certFile = Join-Path $directory 'localhost.crt'
$keyFile = Join-Path $directory 'localhost.key'
git -C $root check-ignore -q .local/tls/localhost.key
if ($LASTEXITCODE -ne 0) { throw 'Local TLS material must be ignored by Git.' }
if (-not (Test-Path -LiteralPath $directory)) {
    [void](New-Item -ItemType Directory -Path $directory)
    $sid = [Security.Principal.WindowsIdentity]::GetCurrent().User.Value
    icacls.exe $directory /inheritance:r /grant:r "*$($sid):(OI)(CI)F" | Out-Null
    if ($LASTEXITCODE -ne 0) { throw 'Unable to restrict the TLS directory.' }
    $key = [Security.Cryptography.RSA]::Create(3072)
    $request = [Security.Cryptography.X509Certificates.CertificateRequest]::new(
        'CN=localhost', $key, [Security.Cryptography.HashAlgorithmName]::SHA256,
        [Security.Cryptography.RSASignaturePadding]::Pkcs1)
    $names = [Security.Cryptography.X509Certificates.SubjectAlternativeNameBuilder]::new()
    $names.AddDnsName('localhost')
    $names.AddIpAddress([Net.IPAddress]::Loopback)
    $request.CertificateExtensions.Add($names.Build())
    $request.CertificateExtensions.Add([Security.Cryptography.X509Certificates.X509BasicConstraintsExtension]::new(
        $false, $false, 0, $true))
    $now = [DateTimeOffset]::UtcNow
    $cert = $request.CreateSelfSigned($now.AddMinutes(-5), $now.AddDays(90))
    [IO.File]::WriteAllText($keyFile, $key.ExportPkcs8PrivateKeyPem())
    [IO.File]::WriteAllText($certFile, $cert.ExportCertificatePem())
    $key.Dispose()
}
$current = [Security.Cryptography.X509Certificates.X509Certificate2]::CreateFromPemFile($certFile, $keyFile)
if ($current.NotAfter -le [datetime]::Now) { throw 'Expired local certificate. Rotate the local TLS directory and rebuild the debug app.' }
Write-Output "Local HTTPS certificate SHA-256 $($current.GetCertHashString('SHA256'))"
