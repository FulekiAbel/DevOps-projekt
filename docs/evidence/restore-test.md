# PostgreSQL restore-próba

- Eredmény: sikeres, 2026-12-11.
- Környezet: ideiglenes PostgreSQL 16 klaszter, `127.0.0.1:55432`; commitazonosító nem érhető el, mert a workspace nem Git repository.
- A próba idején a `PGPASSWORD` csak a folyamat környezetében volt beállítva; a helyi klaszter trust hitelesítést használt.
- Reprodukció: migrációk alkalmazása, egy fiktív `restore-test@example.invalid` felhasználó és tantárgy létrehozása; majd:

  ```powershell
  .\scripts\backup.ps1 -Database postgres -User postgres -HostName 127.0.0.1 -Port 55432 -BackupDirectory $env:TEMP\study-planner-restore-validation -PostgresBin 'C:\Program Files\PostgreSQL\16\bin'
  pg_restore.exe --exit-on-error --no-owner --host=127.0.0.1 --port=55432 --username=postgres --dbname=<üres-visszaállítási-adatbázis> <mentés.dump>
  ```

- Eredmény: a `pg_dump` mentés elkészült; a visszaállítás befejeződött; a Django ORM megtalálta a mentett felhasználót és tantárgyat. A próba-adatbázis és az ideiglenes dump eltávolítva.
