# Bizonyítékok és mérések

Az eredmények a 2026-12-13-i, Windows/PostgreSQL audit során készültek. A workspace nem Git repository, ezért commitazonosító nem áll rendelkezésre. Csak fiktív felhasználói és feladatadatok szerepeltek; a próbákhoz használt ideiglenes PostgreSQL-konténert és image-archívumot eltávolítottuk.

| Ellenőrzés | Tényleges eredmény | Részletek |
|---|---|---|
| Ruff, Django és migrációk | Sikeres | `ruff check .` → All checks passed; `ruff format --check .` → 41 files already formatted; `python manage.py check` → no issues; `python manage.py makemigrations --check --dry-run` → no changes detected. |
| PostgreSQL unit/integration | 46 passed, 1 deselected | `pytest -m "unit or integration" -v`; az egy deselected teszt az E2E markerhez tartozott. A futtatás külön, ideiglenes PostgreSQL 16-on történt. |
| Playwright E2E | 1 passed, 46 deselected | `pytest -m e2e -v`; a teljes regisztráció–terv–elmaradt alkalom–újratervezés folyamat lefutott. |
| OpenAPI | Sikeres validálás | `python manage.py spectacular --file docs/api/openapi.yaml --validate`; az aktuális DRF schema frissítve és validálva. |
| Helm | Sikeres lint és render | A helyi bináris hiányában az `alpine/helm:3.17.3` konténerrel ellenőrizve; dev/staging/prod mind sikeres. |
| Konténer-build, Trivy, SBOM és runtime dependency scan | Helyi build és scan sikeres; nincs CRITICAL finding | A végső image 190 OS-package findingot mutat (0 CRITICAL, 47 HIGH, 59 MEDIUM, 68 LOW, 16 UNKNOWN), Python package finding 0, secret 0; SPDX: 110 csomag; `pip-audit`: no known vulnerabilities. Image ID és reprodukció: [image-scan.md](./image-scan.md), [Trivy JSON](./trivy-image-audit.json), [SPDX SBOM](./study-planner-audit.spdx.json). A GHCR-push és release-artifact továbbra sem történt meg. |
| Prometheus/Grafana/Loki/Alloy | Részlegesen élőben ellenőrizve | Prometheus ready, 5 alert rule betöltve; Loki ready; Grafana 12.1.1 ready és a 8 paneles dashboard provisionálva, benne cluster/pod-state panellel. Az Alloy konfiguráció betöltődött. Az app/exporter scrape és a Kubernetes pod-metika nem futott ebben a külön stackben. |
| Backup/restore | Sikeres tényleges próba | `pg_dump` és tiszta PostgreSQL adatbázisba `pg_restore`, majd ORM-ellenőrzés. Lásd [restore-test.md](./restore-test.md). |
| UI + demóadat végső próba | Sikeres | A Compose login, CSS és JS HTTP 200; demo-login után dashboard HTTP 200, heti naptár/KPI/határidő elemek jelen vannak. Seedelt aktív terv: 5 teljesült, 1 részleges és 21 jövőbeli alkalom. |
| GitHub Actions | Nem futott | A workflow-k actionlint-ellenőrzése sikeres, de nincs remote vagy GitHub Actions run; GHCR-push és GitHub artifact nem készült. |

Az OpenAPI hideg generálásának és a külön API/planner/AI méréseknek részletes eredményei: [load-test.md](./load-test.md). A környezeti akadályok és a teljes követelmény-audit: [platform-audit.md](./platform-audit.md).

## Élő futtatásra váró platformlépések

| Lépés | Állapot | Reprodukció / fennmaradó bizonyíték |
|---|---|---|
| k3d bootstrap | Nem futott; k3d és Kubernetes context nincs | `.\scripts\bootstrap-k3d.ps1`; controller readiness és működő cluster igazolása szükséges. |
| Argo CD sync, digest-promóció és Git rollback | Nem futott; nincs Git remote | Release workflow, [deployment runbook](../runbooks/deployment.md) és [rollback runbook](../runbooks/rollback.md); valódi Git desired-state változás és reconcile kell. |
| Sealed Secrets titkosítás/helyreállítás | Nem futott; kubeseal és célcluster nincs | `.\scripts\seal-local-secrets.ps1 -Environment dev`; csak fiktív titokkal, majd visszafejtés/restore-próbával igazolható. |
| Kiadási GitHub Actions, GHCR digest és artifactok | Nem futott | Valódi tag-trigger és sikeres workflow-run kell. A lokális konténer scan/SBOM nem helyettesíti a GHCR-hez kötött release artifactot. |
| Valós cluster logok és alert firing | Nem futott | k3d/Kubernetes scrape targetek, logforrás és riasztási esemény nélkül csak konfiguráció/runtime readiness igazolt. |

Az új felhasználói útvonalak részletes, ismételhető lépéseit a
[user-flows.md](../user-flows.md) tartalmazza. Az egyetemi értékelési rubric
külön fájlként nem található a repositoryban; a végső beadás-ellenőrzés a
feladatban megadott 10 értékelési területet használta.

Az audit során az izolált Compose stack leállításra és saját audit-volumeneinek eltávolítására került; más konténerhez vagy clusterhez nem nyúltunk.
