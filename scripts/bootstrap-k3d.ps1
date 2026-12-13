param([string]$ClusterName = "study-planner")

$ErrorActionPreference = "Stop"
foreach ($tool in @("k3d", "kubectl", "helm", "kubeseal")) {
    if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) {
        throw "Required tool '$tool' is missing. Install the pinned versions documented in docs/runbooks/deployment.md."
    }
}
$config = Join-Path $PSScriptRoot "..\deploy\k3d\cluster.yaml"
$existing = & k3d cluster list -o json | ConvertFrom-Json
if ($existing | Where-Object { $_.name -eq $ClusterName }) {
    Write-Output "Cluster '$ClusterName' already exists."
} else {
    & k3d cluster create $ClusterName --config $config
    if ($LASTEXITCODE -ne 0) { throw "k3d cluster creation failed." }
}
kubectl create namespace argocd --dry-run=client -o yaml | kubectl apply -f -
helm repo add argo https://argoproj.github.io/argo-helm
helm repo add sealed-secrets https://bitnami-labs.github.io/sealed-secrets
helm repo update
helm upgrade --install argocd argo/argo-cd --namespace argocd --version 8.3.0
helm upgrade --install sealed-secrets sealed-secrets/sealed-secrets --namespace kube-system --version 2.17.2
Write-Output "Bootstrap complete. Wait for controllers and create environment-scoped sealed secrets before syncing applications."
