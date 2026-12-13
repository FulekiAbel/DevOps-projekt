# Követelmények és elfogadási feltételek

| Terület | Elfogadási feltétel | Ellenőrzési hely |
|---|---|---|
| Fiók | E-mail/jelszó regisztráció, bejelentkezés, kilépés, jelszóvalidáció, időkorlátos próbálkozáskorlátozás | `tests/test_api.py`, `tests/test_web.py` |
| Tulajdonosi határ | Idegen tantárgy nem kérhető le és nem használható feladathoz | `tests/test_api.py` |
| Feladat | Típus/nehézség/terjedelem, jövőbeli határidő és elfogadott percbecslés; lejárt feladat dinamikus jelölése és határidőmódosítás nélkül továbbtervezése | `planner/serializers.py`, `planner/forms.py`, `tests/test_api.py` |
| AI | Kikapcsolt, hibás vagy ±25%-on túli válasz fallbacket ad; a hallgató külön fogadja el | `tests/test_estimation.py` |
| Ütemezés | Determinisztikus, elérhetőség és napi maximum szerint korlátozott, validált blokkhosszal/szünettel és számszerű hiánnyal | `tests/test_scheduling.py` |
| Tervverzió | Preview nem aktivál; approve tranzakciós; inputmódosítás previewt stale-re jelöl | `tests/test_api.py` |
| Haladás | Elmaradt = 0 perc; részlegeshez tényleges perc kell; feladat lezárása külön megerősítés | API serializer és magyar dashboard |
| API | OpenAPI 3 séma példákkal és dokumentált 400/403/404 válaszokkal, DRF session-auth, CSRF és route-template metrikák | `docs/api/openapi.yaml`, `planner/schema.py`, `tests/test_metrics.py` |
| Üzemeltetés | PostgreSQL backup/restore, k3d/Helm/Argo CD, megfigyelhetőség | `docs/runbooks/`, `deploy/` |
| CI | PR teszt és kiadás előtti teszt/build/security/SBOM gate | `.github/workflows/` |
| Felhasználói folyamatok | Regisztrációtól a becslésen és tervjóváhagyáson át a naptári előrehaladás és helyreállítás követéséig legalább három dokumentált útvonal; legalább egy E2E-ben igazolt | [`docs/user-flows.md`](user-flows.md), `tests/e2e/test_main_flow.py` |

Az egységidők heurisztikus konfigurációk. A teljesítmény SLO-k célértékek; megfelelésük csak az adott környezetben megismételt mérésből állítható.
