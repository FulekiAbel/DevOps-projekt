# Helyi válaszidő- és planner-mérések

## Módszer és korlátok

A mérések helyi Windows fejlesztői gépen, PostgreSQL 16-tal, kis mintán és kizárólag fiktív adatokkal készültek 2026-12-13-án. Nem termelési SLO-igazolások, és a hálózati, CPU- és adatbázis-környezet nem reprezentál éles terhelést.

Az általános HTTP smoke teszt reprodukálása:

```powershell
python scripts/load-test.py --url http://localhost:8000/api/schema/ --requests 100 --workers 5
```

Ez a segédprogram a publikus OpenAPI végpontot méri. Az autentikált API méréséhez 100 ideiglenes, fiktív felhasználói munkamenettel ellátott `GET /api/tasks/` kérés futott 5 párhuzamos klienssel. A próba user/course/task rekordjait a mérés után töröltük. A planner külön, 30 rögzített bemeneten végzett szabályalapú generálással lett mérve; az AI-várakozás külön, 20 darab 80 ms-os determinisztikus mockhívással. Valódi AI szolgáltatás nem futott.

## Tényleges eredmények

| Folyamat | Minta | P50 | P95 | P99 / kiegészítő adat |
|---|---:|---:|---:|---|
| Hitelesített `GET /api/tasks/`, 5 párhuzamos kliens | 100 kérés, 100 HTTP 200 | 200,8 ms | 286,1 ms | P99 321,9 ms |
| OpenAPI `GET /api/schema/`, előmelegített cache-es lokális próba | 100 kérés, 100 sikeres | 242,1 ms | 441,4 ms | P99 1558,5 ms |
| Szabályalapú `build_plan` | 30 terv | 36,93 ms | 49,32 ms | P99 / maximum 49,75 ms; 0 deficit, 0 hiba, 0 hard-constraint sértés |
| AI adapter-várakozás, késleltetett mock | 20 hívás, külső szolgáltatás nélkül | 89,2 ms | 91,4 ms | Mind a 20 megfigyelés a Prometheus `le="0.1"` bucketjében volt |

Történeti, hideg OpenAPI-generálási próba (2026-12-11, 100 kérés, 5 worker): P50 **2287,1 ms**, P95 **2800,6 ms**, P99 **2999,4 ms**. Ez egy schema-cache miss mérés volt, nem az általános API vagy a planner p95-e. A lassulás oka a drf-spectacular dinamikus séma-generálása volt. A `/api/schema/` most 300 másodperces cache-t használ, a Helm startup pedig a `warm_openapi_cache` paranccsal előmelegíti a gyakori `Accept` formátumokat. A cache host/URL szerint kulcsolt; a nem egyező hoston vagy porton végzett próba hideg cache-t eredményezhet.

Az audit egy külön, nem éles konfigurációjú kísérletben 5 párhuzamos kéréssel indított `runserver`-t `DEBUG=0` és 60 másodperces tartós DB-kapcsolatok mellett. A fejlesztői, szálankénti szerver 100 idle PostgreSQL-kapcsolatig jutott, és 100 kérésből 30 HTTP 500-at adott. A kiváltó ok a `runserver` szálaihoz kötődő, 60 másodpercig nyitva tartott kapcsolatok felhalmozódása volt; ez nem a chartban használt két szinkron Gunicorn worker konfigurációja. A fejlesztői beállítás most `CONN_MAX_AGE=0`; ugyanaz az 5 workeres API-próba ezután 100/100 HTTP 200-zal teljesült, a PostgreSQL sessionök nem halmozódtak fel. A termelési (`DEBUG=0`) Gunicorn beállítás megtartja a 60 másodperces perzisztenciát.

## SLO értelmezése

- API p95 cél: **≤500 ms**. A két helyi API-minta ezt a határt teljesítette, de a hideg OpenAPI schema korábbi p95-e meghaladta. Az eredmény nem bizonyítja az összes API-végpont vagy a termelési SLO teljesülését.
- Szabályalapú tervgenerálás p95 cél: **≤2 s**. A 30 helyi futás p95-e 49,32 ms volt; ez kis, szintetikus minta.
- Az AI-várakozás külön histogramon (`study_planner_ai_request_duration_seconds`) mérődik, nem része a planner-időnek. A 20 mérés kizárólag késleltetett mockot használt, nem külső szolgáltatást.
- A hard-constraint sértések száma e mintában 0; ez nem bizonyítja minden bemenet vagy éles futás hibamentességét.

A mérési metrikákban a route-template, HTTP metódus/státusz, planner eredmény és AI fallback oka szerepelhet. Felhasználói azonosító, e-mail, feladatcím, task ID, token és request ID nincs metricalabelként használva.
