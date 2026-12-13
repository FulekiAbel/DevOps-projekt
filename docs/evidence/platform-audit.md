# Teljes repository-audit

Dátum: 2026-12-13. Az audit a tényleges kódbázis, konfigurációk és helyi futtatási eredmények alapján készült; az előző állapotjelentést nem tekintette bizonyítéknak. A workspace nem Git repository, ezért commit SHA és valódi GitHub Actions-run nem áll rendelkezésre. Csak fiktív tesztadatokat használtunk.

## Véglegesítési ellenőrzések

A végleges repository/image azonosítók: `https://github.com/FulekiAbel/DevOps-projekt.git` és `ghcr.io/fulekiabel/devops-projekt`. A GHCR érték mind a négy Helm values fájlból renderelt image sorban, a Git URL mindhárom Argo CD Applicationben szerepel. A release workflow a GitHub `GITHUB_REPOSITORY` értékét kisbetűsíti, ami ennél a repositorynál ugyanezt a GHCR címet adja.

```text
ruff check .                         All checks passed!
ruff format --check .               41 files already formatted
python manage.py check              System check identified no issues (0 silenced).
actionlint ci.yml release.yml       passed
Helm lint/template dev               succeeded
Helm lint/template staging           succeeded
Helm lint/template prod              succeeded
Grafana dashboard API                8 panels; Cluster & Pod State present
Repository/image placeholder search   0 matches
Trivy CRITICAL release gate          Total: 0 (CRITICAL: 0)
```

Final local image ID: `sha256:f810f0e92512455c535c7828f683c4297d0a673f4440f63658d5476a6a487c62`; a friss Trivy scan 0 CRITICAL és 0 secret findingot, az SPDX SBOM 110 csomagot, a `pip-audit` 0 ismert runtime függőség-sérülékenységet mutat. Részletek: [image-scan.md](./image-scan.md). Ez nem GHCR digest; a GitHub Actions tényleges futtatása és a GHCR push továbbra sem történt meg.

## 1. Környezeti korlátok, kimaradt folyamatok és alternatívák

| Követelmény / folyamat | Állapot | Alkalmazott alternatíva és bizonyíték | Mi maradt ki a teljesítéshez |
|---|---|---|---|
| Unit/integration PostgreSQL-tesztek | Teljesítve | `pytest -m "unit or integration" -v`; az eredményt a végső ellenőrzés adja. | Nincs. |
| Playwright teljes E2E | Teljesítve | `pytest -m e2e -v`; a regisztrációtól az elmaradt alkalom utáni újratervezésig fut. | Nincs. |
| Helm lint és dev/staging/prod render | Teljesítve | Helyi Helm bináris helyett `alpine/helm:3.17.3` konténerben mindhárom values fájl lint/render ellenőrzése sikeres. | Kubernetes API-szerverrel végzett dry-run még nem történt. |
| Renderelt Kubernetes-konfiguráció kritikus hibáinak Trivy-vizsgálata | Teljesítve | Mindhárom környezet Helm-manifesztjeit külön rendereltük; a Trivy 0 CRITICAL konfigurációs találattal végzett. A release workflow most ugyanezt a renderelt kimenetet is vizsgálja és riportolja. | Nem kritikus config findingokat a CRITICAL gate nem blokkol. |
| k3d bootstrap | Csak konfiguráció+dokumentáció | A `scripts/bootstrap-k3d.ps1`, verziózott k3d-konfiguráció és [deployment runbook](../runbooks/deployment.md) rendelkezésre áll. | k3d nincs telepítve, `kubectl` current context nincs beállítva; controller readiness és alkalmazásindítás nem igazolt. |
| Argo CD tényleges sync | Csak konfiguráció+dokumentáció | Három Argo CD Application és deployment eljárás van. | Nincs élő cluster, Git remote vagy Argo CD reconcile bizonyíték. |
| Dev digest push/promóció, staging/prod előléptetés | Csak konfiguráció+dokumentáció | A [release workflow](../../.github/workflows/release.yml) a verified digestet dev values-ba írja; a staging/prod values különálló. | GitHub Actions run, GHCR push, jóváhagyott Git-promóció és Argo sync nem történt. |
| Git-alapú rollback | Csak konfiguráció+dokumentáció | A [rollback runbook](../runbooks/rollback.md) a korábbi digest Git-visszaállítását írja le. | Nincs Git history/remote, ezért commit és Argo rollback próba hiányzik. |
| Sealed Secrets titkosítás és kulcs-helyreállítás | Csak konfiguráció+dokumentáció | `scripts/seal-local-secrets.ps1` véletlen dev/test titkot hoz létre; deployment runbook a controller-kulcs titkos, repositoryn kívüli mentését írja le. | kubeseal és célcluster hiányában titkosítás, visszafejtés és recovery nem futott. SealedSecret kimenetet nem állítunk elő. |
| Konténer-build, Trivy és SBOM | Részleges | A végső image buildje és scanje sikeres; 0 CRITICAL, 47 HIGH OS finding, 59 MEDIUM, 68 LOW, 16 UNKNOWN; Python package finding és secret 0. A forrás Vuln/Secret CRITICAL scanje (a helyi `.env` kizárásával) 0 exit kóddal végzett. A raw filesystem misconfiguration scanner nem tudta YAML-ként értelmezni a Go-templated `deploy/helm/templates/postgres.yaml` fájlt, és a beépített Rego csomag néhány elavult szabálya hibát jelzett; ezért a renderelt dev/staging/prod manifeszteket külön is lefuttattuk Trivy config scanen, 0 CRITICAL eredménnyel. A release workflow ezt a célzott konfigurációs scan-t és riportot is tartalmazza. A korábbi pip vendored certifi CVE a build-only packaging eszközök eltávolításával szűnt meg. Részletek: [image-scan.md](./image-scan.md), [Trivy JSON](./trivy-image-audit.json), [SPDX SBOM](./study-planner-audit.spdx.json). | Nem kritikus OS findings maradtak; a GHCR/release-artifact és valódi CI-run még hiányzik. |
| GitHub Actions tényleges CI/release | Csak konfiguráció+dokumentáció | Mindkét workflow `actionlint` ellenőrzése sikeres; a workflow-k PostgreSQL-, E2E-, scan- és SBOM-lépéseket deklarálnak. | Nincs Git repository/remote és GitHub CLI; PR- vagy tag-triggerű futás nem történt. |
| Prometheus/Grafana/Loki/Alloy runtime | Részleges runtime-ellenőrzés | Az izolált observability Compose stackben Prometheus/Loki/Grafana ready, 5 alert rule betöltve és Alloy konfiguráció betöltve. A dashboard most 8 paneles, köztük a Cluster & Pod State panellel. | A külön stackben a web és postgres-exporter nem futott, így mindkét scrape target down volt; alert firing, tényleges Loki-logbevitel és Kubernetes `kube-state-metrics` nem igazolt. |
| Teljes alkalmazás Compose indulás | Teljesítve | `docker compose config --quiet`, `docker compose up -d --build web`, egészséges PostgreSQL/web szolgáltatások, sikeres `seed_demo_data`; a login, CSS és JS HTTP 200, demo belépés után a heti dashboard HTTP 200. A DB csak `127.0.0.1:5432`-re publikált. A Compose a `.env` értékeit a saját env-betöltésével használta; a fájlt kézzel nem olvastuk ki. | Nincs a helyi indításhoz. |
| PostgreSQL backup/restore | Teljesítve | A korábbi tényleges `pg_dump` → üres adatbázisba `pg_restore` próba ORM-ellenőrzéssel sikeres; részletek: [restore-test.md](./restore-test.md). | Nincs; az eredmény 2026-12-11-i, nem a mostani auditnapon futott. |
| Helyi API/planner/AI mérések | Teljesítve mérésként | API, planner és AI-mock külön mérése, a korábbi hideg OpenAPI-méréssel és SLO-korlátokkal: [load-test.md](./load-test.md). | Éles környezetben, hosszabb időablakban végzett SLO-mérés nincs. |

### Repository- és image-azonosítók, TODO és kikapcsolt tesztek

A megadott végleges azonosítók mind a 7 konfigurációs helyen be vannak állítva:

| Előfordulás | Szerep |
|---|---|
| [values.yaml:3](../../deploy/helm/values.yaml#L3), [values-dev.yaml:3](../../deploy/helm/values-dev.yaml#L3), [values-staging.yaml:3](../../deploy/helm/values-staging.yaml#L3), [values-prod.yaml:3](../../deploy/helm/values-prod.yaml#L3) | `ghcr.io/fulekiabel/devops-projekt` |
| [application-dev.yaml:9](../../deploy/argocd/application-dev.yaml#L9), [application-staging.yaml:9](../../deploy/argocd/application-staging.yaml#L9), [application-prod.yaml:9](../../deploy/argocd/application-prod.yaml#L9) | `https://github.com/FulekiAbel/DevOps-projekt.git` |

A release workflow a GitHub `GITHUB_REPOSITORY` értékét kisbetűsíti, így a GHCR név `ghcr.io/fulekiabel/devops-projekt`; ezt a [release.yml](../../.github/workflows/release.yml#L93) állítja elő. Az összes projektfájlon végzett végső keresésben nincs repository- vagy image-placeholder. A teljes projektfájlokon végzett keresés nem talált implementációs `TODO`, `FIXME`, `NotImplementedError`, üres Python `pass` stubot, sem `skip`/`xfail` tesztdekorátort. A backup script `Select-Object -Skip 3` része a 3 mentéses retention logika, nem tesztkikapcsolás. A `.env.example` helyőrzőket tartalmaz; a helyi `.env` tartalmát nem olvastuk.

## 2. Funkcionális, biztonsági, CI/CD- és dokumentációs követelmény-audit

| Követelménycsoport | Státusz | Bizonyíték és megállapítás |
|---|---|---|
| Tulajdonosi adatelkülönítés és IDOR-védelem | Megfelel | Az owner-scoped viewsetek és querysetek `request.user` alapján szűrnek ([api_views.py:174](../../planner/api_views.py#L174), [api_views.py:222](../../planner/api_views.py#L222), [api_views.py:277](../../planner/api_views.py#L277), [api_views.py:531](../../planner/api_views.py#L531)); idegen azonosítós integrációs teszt: [test_api.py:15](../../tests/test_api.py#L15). |
| Login rate-limit, CSRF és session-cookie | Megfelel | Alapérték 5 hiba/900 s, konfigurálható, lejáró tiltás ([settings.py:161](../../config/settings.py#L161), [authentication.py:12](../../planner/services/authentication.py#L12)); CSRF middleware és secure production cookie beállítások ([settings.py:51](../../config/settings.py#L51), [settings.py:127](../../config/settings.py#L127)); tesztek: [test_api.py:352](../../tests/test_api.py#L352), [test_api.py:386](../../tests/test_api.py#L386). |
| Napló- és metrikaprivát szféra | Megfelel | A strukturált logger csak engedélyezett kontextust ír ([logging.py:16](../../planner/logging.py#L16)); metrikákban route-template, metódus és státusz látszott, az élő `/metrics` ellenőrzés 0 user/email/task/session/token/request ID címkét talált. |
| UTC tárolás és Budapest-időzóna | Megfelel | `USE_TZ=True`, `TIME_ZONE="Europe/Budapest"` ([settings.py:114](../../config/settings.py#L114)). |
| Blokkhossz, 5 perces lépés és 10 perces szünet | Megfelel | DB-korlát 25–120 perc/5 perc ([models.py:203](../../planner/models.py#L203)); a planner és a validátor is 10 perces szünetet tart ([scheduling.py:18](../../planner/services/scheduling.py#L18), [scheduling.py:335](../../planner/services/scheduling.py#L335)); unit teszt: [test_scheduling.py:16](../../tests/test_scheduling.py#L16). |
| Determinisztikus terv, hard constraint, részleges terv/kockázat | Megfelel | Külön tervvalidátor ([scheduling.py:288](../../planner/services/scheduling.py#L288)); determinisztikus, napi limitet és szünetet ellenőrző teszt: [test_scheduling.py:39](../../tests/test_scheduling.py#L39). |
| Preview, tranzakciós approve, verzió-immutabilitás és restore | Megfelel | A preview külön verziót hoz létre; az approve tranzakciós ([plans.py:9](../../planner/services/plans.py#L9)), az aktív tervre DB unique constraint van ([models.py:268](../../planner/models.py#L268)); restore új tervet generál új inputokkal ([api_views.py:595](../../planner/api_views.py#L595)); API nézetek read-only plan listából indulnak ([api_views.py:526](../../planner/api_views.py#L526)). |
| `stale` inputváltozások és title-only változás | Megfelel | Inputmódosítások owner-scoped invalidációt hívnak ([plans.py:66](../../planner/services/plans.py#L66)); title-only változás tesztje: [test_api.py:148](../../tests/test_api.py#L148). |
| Session-befejezés és személyes tempó | Megfelel | Befejezett session nem zárja le a taskot ([test_api.py:91](../../tests/test_api.py#L91)); legalább 3 mérés után 10%, 5-től 30% mediánkorrekció ([estimating.py:24](../../planner/services/estimating.py#L24), [estimating.py:48](../../planner/services/estimating.py#L48)); küszöb- és mediántesztek: [test_estimation.py:34](../../tests/test_estimation.py#L34), [test_estimation.py:75](../../tests/test_estimation.py#L75). |
| AI privacy, timeout, tolerancia és fallback | Megfelel | Payload pontosan 4 strukturált mező, nincs azonosító/cím ([estimating.py:80](../../planner/services/estimating.py#L80)); 10 s timeout, retry nincs ([ai.py:16](../../planner/services/ai.py#L16)); ±25% felett elutasít ([estimating.py:102](../../planner/services/estimating.py#L102)); mock, hibás válasz és fallback tesztek: [test_estimation.py:90](../../tests/test_estimation.py#L90), [test_estimation.py:118](../../tests/test_estimation.py#L118), [test_estimation.py:134](../../tests/test_estimation.py#L134). |
| DRF API és OpenAPI-séma | Megfelel | A `spectacular --validate` sikeres; 25 path, 42 művelet, 7 példa-blokk, válaszkódok: 200/201/204/400/403/404/429. A hibaválaszokat közös schema hook egészíti ki ([schema.py:1](../../planner/schema.py#L1)). |
| API SLO (p95 ≤500 ms) | Részleges | Helyi autentikált task-lista p95 286,1 ms, OpenAPI cache-es p95 441,4 ms; a korábbi hideg schema p95 2800,6 ms volt. Kis lokális minták, nem általános vagy termelési SLO-igazolás; részletek [load-test.md](./load-test.md). |
| Planner SLO (p95 ≤2 s), AI-várakozás külön | Részleges | Helyi szabályalapú planner p95 49,32 ms; mock AI-várakozás külön histogramon p95 91,4 ms. Nincs termelési/valós szolgáltatói mérés ([metrics.py](../../planner/metrics.py)). |
| PostgreSQL mentés és helyreállítás | Megfelel | A [restore-test.md](./restore-test.md) tényleges mentés/visszaállítás és ORM-ellenőrzés eredményét rögzíti; a backup script a repositoryn kívüli célkönyvtárat és 3 mentéses retentiont ellenőrzi ([backup.ps1](../../scripts/backup.ps1)). |
| Container build, source/dependency scan, image scan és SBOM | Részleges | A `Dockerfile` explicit patch-tag base image-et használ, majd a telepítés után eltávolítja a build-only pip/setuptools/wheel eszközöket; emiatt a korábbi pip-vendored certifi `CVE-2026-144304` nem jelenik meg a végső image scanben. Friss Trivy: 0 CRITICAL, 47 HIGH (OS), 59 MEDIUM, 68 LOW, 16 UNKNOWN, 0 Python finding, 0 secret; SPDX 110 csomag. Nincs `.trivyignore`. Friss `pip-audit -r requirements.txt` tiszta. GitHub release artifact és GHCR digest-push még nincs. |
| GitHub Actions release-gate és GHCR publikálás | Részleges | A workflow-k statikus actionlint-ellenőrzése sikeres; valódi workflow-futás, artifactfeltöltés és digest-alapú dev deploy nem történt. |
| Helm/GitOps/k3d/Sealed Secrets | Részleges | Helm render mindhárom környezetre sikeres. A k3d/Argo/Sealed Secrets deklaratív fájljai és runbookjai megvannak, de a clusterfolyamatok ténylegesen nem futottak. |
| Dashboard, Loki-logok, alert és cluster-state | Részleges | A Grafana 12.1.1 izolált futtatásában a dashboard API visszaadta mind a 8 panelt és az új Cluster & Pod State panelt. JSON parsing sikeres; a panel `up`, `kube_pod_status_phase` és `kube_pod_container_status_waiting` metrikákat kérdez. Az előző izolált Compose futásban 5 Prometheus rule betöltődött. A Kubernetes pod metrikák, scrape targetek, tényleges logbevitel és alert firing nem igazolt. |
| README, architektúra, requirements, döntések, runbook, AI-usage, evidence | Részleges | A dokumentumok léteznek, az audit- és teljesítmény-bizonyítékot frissítettük; a valós cluster release/rollback/Sealed Secrets lépések futtathatóságát csak tényleges clusterben lehet lezárni. |

## 3. Élő parancsok és nyers kimenetkivonatok

Végső ellenőrző parancsok:

```text
>>> ruff check .
All checks passed!
>>> ruff format --check .
41 files already formatted
>>> python manage.py check
System check identified no issues (0 silenced).
>>> python manage.py makemigrations --check --dry-run
No changes detected
>>> python manage.py spectacular --file docs/api/openapi.yaml --validate
```

Az OpenAPI-parancs 0 exit kóddal végzett; a schema 25 pathot és 42 DRF műveletet tartalmazott.

```text
>>> pytest -m "unit or integration" -v
46 passed, 1 deselected
>>> pytest -m e2e -v
1 passed, 46 deselected
```

A live `/metrics` kérés HTTP 200-at adott. A 14 `study_planner_*` metrikacsalád között külön szerepel az API válaszidő-hisztogramja, a tervgenerálás ideje, az AI-várakozás, valamint a tervhibák és hard-constraint-sértések számlálója. Ezek alkalmazásszintű label-kulcsai `method`, `route`, `status`, `le`; a teljes Prometheus kimenetben ezen felül csak korlátozott Python/runtime label-ek jelentek meg. Nem volt user ID, e-mail, task ID/cím, session token vagy request ID. A séma live JSON végpontja 25 pathot, 42 műveletet és 200/201/204/400/403/404/429 válaszkódokat adott. A mentett YAML és az élő séma path/method/response hármasainak összevetése 0 eltérést talált. A teljesítményeredmények és a korábbi 500-as runserver-terhelés okának javítása a [load-test.md](./load-test.md) fájlban szerepel.

## 4. Végső beadás előtti kiegészítő ellenőrzés

```text
ruff check .                                      All checks passed!
ruff format --check .                            41 files already formatted
python manage.py check                           System check identified no issues
python manage.py makemigrations --check --dry-run No changes detected
pytest -m "unit or integration" -v               46 passed, 1 deselected
pytest -m e2e -v                                  1 passed, 46 deselected
pip-audit -r requirements.txt                    No known vulnerabilities found
Trivy current local image                        0 CRITICAL, 0 secret findings
Trivy rendered Helm manifests (dev/staging/prod)  0 CRITICAL misconfiguration findings
SPDX SBOM current local image                    110 packages
actionlint 1.7.7 (container)                    passed
Helm lint/template dev, staging, prod            passed
```

Az OpenAPI `spectacular --validate` parancs sikeres; a Grafana dashboard JSON
érvényes, nyolc panelt tartalmaz, köztük a `Cluster & Pod State` panelt. A
Compose demo fiók ellenőrzése öt teljesült, egy részleges és 21 jövőbeli
alkalmat talált az aktív tervben. A login, stylesheet és JavaScript HTTP
státusza 200; autentikált demo dashboard státusza 200.

A forrásfájlok token-/kulcsminta-ellenőrzése a helyi `.env` kihagyásával 121
szövegfájlt vizsgált, és nem talált felismerhető live token, privát kulcs vagy
nem helyőrző hitelesítő adat mintát; a Trivy vuln/secret CRITICAL scan is 0
exit kóddal végzett. A raw filesystem misconfiguration vizsgálat parse- és
Rego figyelmeztetései miatt a Helm outputot mindhárom környezetre külön
rendereltük és Trivy configuration scanen ellenőriztük; ez 0 CRITICAL
találatot adott.
A helyi `.env` fájl jelen van, a `.gitignore` első sora kizárja; a tartalmát
nem olvastuk. A `git status` nem futtatható, mert ez a munkakönyvtár nem Git
repository, és nem inicializáltuk automatikusan. A különálló hivatalos
egyetemi rubrikafájl nincs a repositoryban; a záró táblázat a felhasználó
által megadott tíz területet használja.

A gyökér Compose alkalmazás szándékosan futva maradt. Az ideiglenes
PostgreSQL tesztkonténerek és image-archívumok eltávolításra kerültek; más
konténerhez vagy clusterhez nem nyúltunk.
