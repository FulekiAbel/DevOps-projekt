param(
    [Parameter(Mandatory = $true)][ValidateSet("dev", "test")][string]$Environment,
    [string]$ClusterName = "study-planner"
)

$ErrorActionPreference = "Stop"
$namespace = "study-planner-$Environment"
$secretName = "$namespace-secrets"
$temporary = Join-Path $env:TEMP ("study-planner-secret-{0}.yaml" -f [Guid]::NewGuid())
$output = Join-Path $PSScriptRoot "..\deploy\sealed-secrets\$Environment.yaml"
$generator = [Security.Cryptography.RandomNumberGenerator]::Create()
$keyBytes = New-Object byte[] 48
$passwordBytes = New-Object byte[] 36
$generator.GetBytes($keyBytes)
$generator.GetBytes($passwordBytes)
$generator.Dispose()
$randomKey = [Convert]::ToBase64String($keyBytes)
$randomPassword = [Convert]::ToBase64String($passwordBytes)
$secretYaml = @"
apiVersion: v1
kind: Secret
metadata:
  name: $secretName
  namespace: $namespace
type: Opaque
stringData:
  DJANGO_SECRET_KEY: "$randomKey"
  POSTGRES_PASSWORD: "$randomPassword"
"@
try {
    Set-Content -LiteralPath $temporary -Value $secretYaml -NoNewline
    kubectl create namespace $namespace --dry-run=client -o yaml | kubectl apply -f -
    $certificate = Join-Path $env:TEMP "study-planner-sealed-secrets.crt"
    kubeseal --controller-name sealed-secrets --controller-namespace kube-system --fetch-cert |
        Set-Content -LiteralPath $certificate -Encoding ascii
    if ($LASTEXITCODE -ne 0) { throw "Could not fetch the Sealed Secrets public certificate." }
    Get-Content -Raw -LiteralPath $temporary |
        kubeseal --format yaml --scope namespace-wide --cert $certificate |
        Set-Content -LiteralPath $output -Encoding utf8
    if ($LASTEXITCODE -ne 0) { throw "Could not seal the local demo secret." }
    Write-Output "Encrypted development secret written to $output; plaintext was temporary and will be removed."
} finally {
    Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $certificate -Force -ErrorAction SilentlyContinue
}
