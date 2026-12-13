# Tanulási terv és haladási asszisztens

Magyar nyelvű, többfelhasználós tanulástervező Django sablonfelülettel és DRF API-val. A tervező determinisztikus, a működéséhez nem kell külső AI. Az AI csak ellenőrzött időbecslési javaslatot adhat; az elfogadott becslést a hallgató hagyja jóvá.

## Helyi indítás

Szükséges: Python 3.11+, Docker Compose v2. A helyi PostgreSQL szolgáltatás a Compose adatbázisából indul; a host tesztfuttató számára a `127.0.0.1:5432` címen érhető el. Ha a host port foglalt, állítsd át a `.env` fájlban a `POSTGRES_HOST_PORT` értékét, és a tesztkörnyezet `POSTGRES_PORT` értékét is igazítsd hozzá.

```powershell
Copy-Item .env.example .env
# Szerkessz csak helyi, kitalált fejlesztési értékeket a .env fájlban.
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
docker compose up --build
```

Nyisd meg a http://localhost:8000 címet, majd regisztrálj. Az OpenAPI leírás a http://localhost:8000/api/docs/ címen, a Prometheus metrikák a http://localhost:8000/metrics címen érhetők el.

## Tesztek és ellenőrzések

Az alkalmazás és a pytest kizárólag PostgreSQL-t használ; SQLite nincs beállítva.

```powershell
python manage.py check
ruff check .
ruff format --check .
python manage.py makemigrations --check --dry-run
pytest -m "unit or integration"
pytest -m e2e
```

Playwright böngésző hiányakor: `python -m playwright install chromium`. A Compose a PostgreSQL portot csak a helyi loopback interfészre publikálja. A `python manage.py` és pytest hostfolyamatokhoz a Django nem tölti be automatikusan a `.env` fájlt, ezért állítsd be ugyanazokat a kapcsolatértékeket a PowerShell-folyamatban. A jelszót a helyi `.env` értékével egyezően add meg; ne írd be forráskódba vagy dokumentációba:

```powershell
$env:POSTGRES_HOST = "127.0.0.1"
$env:POSTGRES_PORT = "5432" # Egyezzen a .env POSTGRES_HOST_PORT értékével.
$env:POSTGRES_DB = "study_planner"
$env:POSTGRES_USER = "study_planner"
$securePassword = Read-Host "Compose PostgreSQL-jelszó" -AsSecureString
$env:POSTGRES_PASSWORD = [System.Net.NetworkCredential]::new("", $securePassword).Password

python manage.py check
python manage.py makemigrations --check --dry-run
pytest -m "unit or integration" -v
pytest -m e2e -v

Remove-Item Env:\POSTGRES_HOST, Env:\POSTGRES_PORT, Env:\POSTGRES_DB, Env:\POSTGRES_USER, Env:\POSTGRES_PASSWORD
```

A pytest tesztadatbázisának létrehozásához a megadott PostgreSQL-felhasználónak rendelkeznie kell `CREATEDB` jogosultsággal; a helyi Compose adatbázis ezt a fejlesztői felhasználónak biztosítja.

## Demonstrációs fiók és mintaadatok

A kizárólag fiktív demonstrációs fiók tantárgyakkal, aktív határidős feladatokkal, elérhetőséggel és jóváhagyott tanulási tervvel tölthető fel. Az aktív terv több teljesült és részlegesen teljesített, mért alkalmat, valamint a következő napokra ütemezett blokkokat is tartalmaz; ezekkel a dashboardon azonnal látható a haladás és a közelgő terhelés. A parancs újrafuttatáskor az adott demo-fiók saját adatait tiszta állapotban újraépíti; más felhasználók adatait nem módosítja. A határidők mindig a futtatáskori dátumhoz képest kerülnek kiszámításra.

Futó Docker Compose alkalmazásnál:

```powershell
docker compose exec web python manage.py seed_demo_data
```

Helyi Python-környezetből, a virtuális környezet aktiválása és a PostgreSQL beállítása után:

```powershell
python manage.py seed_demo_data
```

Belépési adatok:

- E-mail: `hallgato@demo.example.hu`
- Jelszó: `DemoHallgato2026!`

Ezek kizárólag a fiktív helyi demo-fiókhoz tartozó tesztadatok; a jelszót ne használd más fiókhoz, és ne tedd ki nyilvános vagy éles környezetbe. A parancs minden futáskor visszaállítja ezt a fiók jelszavát a fenti demo-értékre.

## Fejlesztési jegyzetek

- A rule-based kezdőbecslési paraméterek a `config/settings.py` fájlban vannak; heurisztikák, nem kutatási eredmények.
- Az AI bekapcsolása opcionális. Kulcs és szolgáltatás nélkül a szabályalapú folyamat működik.
- `docker compose down` megőrzi a PostgreSQL named volume-ot. Az eltávolítás előtt készíts backupot.
- A `deploy/` könyvtár a helyi k3d/GitOps demonstráció deklaratív konfigurációját tartalmazza; felhős Terraform nincs.

## k3d és GitOps

Végleges Git repository: <https://github.com/FulekiAbel/DevOps-projekt>; GHCR image: `ghcr.io/fulekiabel/devops-projekt`. Részletes telepítés: [docs/runbooks/deployment.md](docs/runbooks/deployment.md). Röviden: telepítsd a dokumentált k3d, kubectl, Helm, Argo CD és kubeseal eszközöket, futtasd a `scripts/bootstrap-k3d.ps1` szkriptet, majd a telepítési runbook szerint hozd létre az elkülönített fejlesztői titkokat és namespace-eket. A Sealed Secrets visszafejtő kulcsa klaszteren kívül marad.

PR-eken gyors PostgreSQL-es tesztkapu fut; release tag esetén teljes teszt, image-ellenőrzés és SBOM előállítás következik. A GHCR image digestjét használjuk; staging/prod előléptetés Gitben jóváhagyott values-változtatás. Részletek: [docs/architecture.md](docs/architecture.md) és [docs/runbooks/rollback.md](docs/runbooks/rollback.md).

## Adatmentés

Kiadás előtt PostgreSQL `pg_dump` backup szükséges. A Windows PowerShell szkriptek és a restore teszt eljárása: [docs/runbooks/backup-restore.md](docs/runbooks/backup-restore.md). A backup könyvtár a repositoryn kívül van, az utolsó három archívum marad meg.

## Dokumentáció

- [Követelmények és ellenőrzések](docs/requirements.md)
- [Hallgatói végponttól végpontig folyamatok](docs/user-flows.md)
- [Architektúra](docs/architecture.md)
- [Döntési napló](docs/decisions/0001-local-platform.md)
- [API és schema](docs/api/openapi.yaml)
- [Üzemeltetési eljárások](docs/runbooks/)
- [Bizonyítékok és mérési napló](docs/evidence/)
- [AI-használati napló](docs/ai-usage.md)
