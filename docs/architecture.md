# Architektúra

## Rendszerhatár

Az alkalmazás egy Django moduláris monolit PostgreSQL-lel. A Django sablonok szolgálják ki a magyar webes felületet; a DRF session-authenticated API ugyanazt a domainmodellt és szolgáltatásréteget használja. Külső scheduler vagy kötelező AI szolgáltatás nincs.

A statikus CSS/JavaScript a Django app `static/` könyvtárában van, gyűjtését a `collectstatic`, kiszolgálását a production middleware-láncba telepített WhiteNoise végzi. A Compose PostgreSQL portja csak a host loopback címére publikált, hogy a host oldali PostgreSQL-tesztek a konténer adatbázisához tudjanak csatlakozni.

## Modulok és adatfolyam

- `planner.models`: felhasználó, tantárgy, feladat, elérhetőség, beállítás, becslés, tervverzió és tanulási alkalom.
- `planner.serializers`, `api_views`, `web_views`: validált HTTP-határok, session auth, CSRF és tulajdonos szerinti queryset-szűrés; `planner.schema` egységes 403/404 válaszokat ír az OpenAPI leírásba.
- `planner.services.estimating`: típus/nehézség/terjedelem alapú heurisztika és opcionális, személyes mért adatokból képzett korrekció.
- `planner.services.ai`: HTTP adapter vagy determinisztikus teszt mock; csak strukturált, azonosítómentes mezőket továbbít.
- `planner.services.scheduling`: Europe/Budapest időzóna, ismétlődő idősávok és dátumkivételek alapján determinisztikus, határidő-korlátos tervezés.
- `planner.services.plans`: tranzakciós tervaktiválás és stale-jelölés.
- `planner.metrics`, `planner.middleware`: HTTP route-template SLI-k, külön szabályalapú planner- és AI-várakozási hisztogramok, valamint rögzített címkeértékű számlálók.

Az előnézet JSON snapshotként jön létre, ezért nem változtatja meg az aktív verziót. Jóváhagyás felhasználói zárolással, tranzakcióban váltja le az aktív tervet, majd létrehozza az alkalmakat. Az aktív tervből elavult terv marad meg; a régi verzió adatai és teljesült alkalmai nem íródnak át.

Az előnézet és az ütemező az aktív, nem archivált tantárgyak feladataira készül. A tervező a snapshot előállítása után független keménykorlát-ellenőrzést végez; hibás tervet nem ad vissza jóváhagyhatóként. Az admin felület nem módosíthat vagy törölhet tervverziót/alkalmat. Lejárt aktív feladatnál az API számított `is_overdue` jelzőt ad; a státusz és az eredeti határidő változatlan. Az ilyen feladatok az aktív, még le nem zárt feladatok jövőbeli kapacitásába kerülnek, a nem lejárt határidejű feladatok után. Ha nincs más jövőbeli határidő, a tervező a `OVERDUE_PLANNING_DAYS` (alapértelmezésben 7 nap) gördülő horizontját használja. Lejárt feladat esetén a kockázat mindig magas marad.

## Adatvédelem és jogosultság

Minden listázás, módosítás és részletes lekérés az autentikált felhasználó querysetjéből indul. A feladat tantárgyának tulajdonosa szerveroldalon ellenőrzött. A session-authenticated API változtató kéréseit a DRF CSRF-ellenőrzése védi; publikus bejelentkezési/regisztrációs API-ra külön CSRF-dekorátor vonatkozik. A rate-limit kulcs e-mail helyett annak SHA-256 lenyomatát tartalmazza.

## Tervezési szabályok

Az aktív feladatokat határidő, azonos határidőnél arányos hátralévő munka, végül stabil adatbázis-azonosító rendezi. Kezdés csak elérhető idősávban, aktuális napon a következő 5 perces pontra kerekítve történhet. A napi tanulási maximum tanulási percekre vonatkozik; két alkalom között 10 naptári perc szünet van. Dátumkivétel az adott nap teljes ismétlődő beosztását felülírja. A heti cél tájékoztató jellegű, nem kemény korlát.

A hiányzó munka mennyisége percben szerepel. Negatív határidő-tartalék magas, egy blokknál kisebb tartalék szűkös kockázat. Az AI nem hozhat létre naptári alkalmat.

## Tárolás, idő és API

PostgreSQL az egyetlen támogatott alkalmazás-adatbázis. A tárolt időbélyegek timezone-aware UTC-ként kerülnek adatbázisba, a felület Europe/Budapest időzónát használ. Az OpenAPI schema géppel generálható `python manage.py spectacular --file docs/api/openapi.yaml --validate` paranccsal.

## Helyi platform

Docker Compose szolgál helyi fejlesztésre. A `deploy/` könyvtár k3d-re telepíthető Helm és Argo CD kívánt állapotot tartalmaz; többfelhős vagy felhős Terraform nem része a rendszernek. Prometheus csak alacsony kardinalitású URL-route sablont, metódust, státuszt és tervezési eredményt mér. A `study_planner_plan_generation_seconds` a szabályalapú tervezőt és a hard-constraint ellenőrzést, a `study_planner_ai_request_duration_seconds` kizárólag az opcionális AI adapter várakozását méri. Egy histogram létrejötte önmagában nem bizonyítja az SLO teljesülését.
