# Helyi k3d/GitOps telepítés

## Szükséges eszközök

Telepítsd és ellenőrizd a dokumentált verziókat: k3d 5.8.x, kubectl 1.32.x, Helm 3.17.x, kubeseal 0.30.x, Docker Engine 25+. A verziók a k3d Kubernetes v1.32 klaszterrel és chartokkal együtt változtathatók; frissítéskor futtasd újra a Helm renderelést és PostgreSQL/Playwright teszteket.

## Bootstrap

1. Állítsd be a helyi Docker daemont.
2. `.\scripts\bootstrap-k3d.ps1` létrehozza a konfigurált klasztert, telepíti az Argo CD és Sealed Secrets controllert.
3. Várd meg mindkét controller readiness állapotát.
4. `.\scripts\seal-local-secrets.ps1 -Environment dev` véletlen tesztkulcsot generál, rövid életű plaintext fájlból SealedSecretet hoz létre és eltávolítja a plaintextet. A titkosító kulcs a klaszterből nem exportálódik a repositoryba.
5. A GitOps manifestek a `https://github.com/FulekiAbel/DevOps-projekt.git` repositoryt, a Helm chart pedig a `ghcr.io/fulekiabel/devops-projekt` image-et használja. Az Argo CD számára tedd elérhetővé a repositoryt, és a GHCR image-et publikáld a release workflow-val.
6. Ellenőrizd `helm template study-planner deploy/helm -f deploy/helm/values-dev.yaml`, majd alkalmazd az Argo CD Applicationt.
7. Fejlesztői belépés: `http://study-planner.localhost:8080` (ha a helyi resolver nem oldja fel, használd a `http://localhost:8080` címet host headerrel).

A Helm release namespace-enként saját PostgreSQL StatefulSetet, adatbázist, felhasználót és PVC-t hoz létre. A dev/staging/prod értékek külön adatbázisnévvel és Kubernetes namespace-szel rendelkeznek. Ez a helyi demonstráció nem termelési HA adatbázis.

Az alkalmazás indítóparancsa migráció után létrehozza a megosztott DatabaseCache táblát, majd a `warm_openapi_cache` paranccsal előmelegíti az OpenAPI JSON/YAML válaszokat, mielőtt elindítaná a Gunicorn workereket. Cache-módosítás vagy manuális telepítés után ezt a sorrendet tartsd meg; a parancs a beállított `ALLOWED_HOSTS` első konkrét hostját használja.

Az összes környezet sablonját ellenőrizd a bootstrap előtt:

```powershell
foreach ($environment in @("dev", "staging", "prod")) {
  helm lint deploy/helm -f "deploy/helm/values-$environment.yaml"
  helm template study-planner deploy/helm -f "deploy/helm/values-$environment.yaml" | kubectl apply --dry-run=client -f -
}
```

## Titokkezelés

Dev/test demohoz kizárólag a `seal-local-secrets.ps1` által generált dummy titkok használhatók. Staging/prod titkokat a célklaszter adminisztrátora generálja, és a célklaszter nyilvános kulcsával sealeli; az admin titkos visszafejtő kulcsát titkos, repository-n kívüli backupba kell menteni. Visszaállításkor a kulcsot csak az ellenőrzött Sealed Secrets controller restore eljárással töltsd vissza. Soha ne commitolj Secret YAML-t, plaintext .env fájlt vagy controller private key-t.

Kulcs-helyreállítás előtt állítsd le a Secret-objektumok létrehozását és a GitOps syncet, ellenőrizd a backup hozzáférését és integritását, majd a cluster-admin jogosultságú, titkosított és auditált folyamatban töltsd vissza a kulcsot a Sealed Secrets controller namespace-ébe. Ne mentsd ki a kulcsot lemezre vagy shell historyba; indítsd újra a controllert, ellenőrizd egy fiktív dev SealedSecret visszafejtését, majd engedélyezd újra a syncet. A recovery titkos kulcsot nem tartalmazó próba dokumentálandó a célklaszter üzemeltetési naplójában.

## GitOps és előléptetés

- CI csak sikeres teszt, függőség-ellenőrzés és image scan után publikálja a képet.
- A `release.yml` digestet ír a dev values-ba; Argo CD reconcile automatikus.
- staging és prod values módosítása review-zott Git commitban történik. A pontos digestet kell átmásolni, új image build nélkül.
- Rollbackhez az előző digest visszaállítása Gitben történik; lásd [rollback runbook](rollback.md).

## Megfigyelhetőség

Kombinált Compose stack esetén:

```powershell
docker compose --profile observability -f docker-compose.yml -f deploy/observability/docker-compose.yml up --build
```

Grafana: `http://localhost:3000`, Prometheus: `http://localhost:9090`, Loki: `http://localhost:3100`. A Grafana jelszót csak helyi `.env`-be állítsd. A Loki/Alloy log source a Kubernetes konténerlog útvonalát olvassa; más lokális környezetben a mount útvonalat igazítsd. A helyi stack 7 napos megőrzésre van korlátozva.
