# PostgreSQL mentés és visszaállítás

## Mentés kiadás előtt

Windows PowerShellből add meg a kapcsolatot és a repository-n kívüli mentési könyvtárat. A `PGPASSWORD` csak a jelenlegi folyamat környezeti változója legyen; ne add át parancssori argumentumként, ne írd fájlba és ne naplózd.

```powershell
$env:PGPASSWORD = Read-Host "Helyi DB-jelszó"
.\scripts\backup.ps1 -Database study_planner -User study_planner `
  -HostName localhost -Port 5432 `
  -BackupDirectory "$env:LOCALAPPDATA\StudyPlannerBackups"
Remove-Item Env:\PGPASSWORD
```

A mentési script a repository alatti útvonalat elutasítja, `pg_dump` custom formátumot használ, és adatbázisonként a legutóbbi három mentést őrzi meg. A k3d klaszter törlése nem törli a fenti helyi backup könyvtárat.

## Üres adatbázis visszaállítása

Hozz létre előre egy üres PostgreSQL adatbázist, majd futtasd:

```powershell
$env:PGPASSWORD = Read-Host "Helyi DB-jelszó"
.\scripts\restore.ps1 -BackupFile "$env:LOCALAPPDATA\StudyPlannerBackups\study-planner-study_planner-YYYYMMDD-HHMMSS.dump" `
  -Database study_planner_restore -User study_planner `
  -HostName localhost -Port 5432 -ConfirmRestore
Remove-Item Env:\PGPASSWORD
```

Ellenőrizd a `django_migrations` tábla meglétét, majd állítsd a `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` környezeti változókat a visszaállított célra, és futtasd:

```powershell
python manage.py showmigrations --plan
python manage.py check
```

Ezután ellenőrizz egy ismert, fiktív rekordot alkalmazás-ORM-mel vagy SQL-lekérdezéssel, és futtasd a releváns API smoke tesztet. Éles adatbázisra restore előtt készíts külön új mentést és egyeztess az üzemeltetővel. A restore script nem törli vagy üríti automatikusan a célt.

## Próba

A restore próbát tiszta, eldobható PostgreSQL adatbázison kell elvégezni. Ne tekintsd sikeresnek pusztán a `pg_restore` 0 kódját; ellenőrizd a sémát, a `django_migrations` táblát és az alkalmazás elindulását. A tényleges környezeti mérés a [restore evidence](../evidence/restore-test.md) fájlba kerüljön.
