# AI-használati napló

- A fő tervezés szabályalapú és AI nélkül fut; az ütemező nem hív AI-t.
- Az AI-adapter kizárólag típus, nehézség, terjedelem és feladattípus/nehézség szerinti, összesített korábbi tényleges perceket küldhet. Feladatnév, tantárgy, e-mail, fiókazonosító, jegyzet és hitelesítő adat nem része a payloadnak.
- Az adapter 10 másodperces HTTP timeoutot és nulla automatikus újrapróbálást használ. A nem egész, nem véges, érvénytelen vagy 25%-os tolerancián túli javaslatot elutasítja; kiesés vagy kikapcsolt integráció esetén a szabályalapú érték marad.
- A felhasználó külön végponton fogadja el vagy módosítja a becslést; egy érvényes AI-válasz sem írja át automatikusan a jóváhagyott perceket.
- A `MockEstimator` tesztben ellenőrzi a payload mezőit és az elfogadási/fallback viselkedést.
- Az AI-hívás várakozási ideje a `study_planner_ai_request_duration_seconds` metrikán különül el a szabályalapú planner-időtől.
- Valós API-kulcsot nem használtunk. Külső AI szolgáltatással végzett mérés nem történt.

## Legutóbbi felületi és demo-adat módosítások

- AI-támogatással készült a Study-Track ihletésű, Django sablonokra, vanilla
  JavaScriptre és CSS-re épülő heti naptáras felület, valamint a demó
  adatfeltöltés integrációs ellenőrzése. A `seed_demo_data` kizárólag
  fiktív, relatív dátumú adatokat generál; nem hív AI-szolgáltatást.
- Elfogadott javaslat: a 7 napos naptár, KPI-k, tantárgyi haladás és
  alkalomállapot-rögzítés a meglévő Django/DRF architektúrában valósul meg.
  Ellenőrzés: `tests/test_web.py` naptárrenderelési tesztje, valamint a
  `tests/e2e/test_main_flow.py` teljes böngészős folyamata.
- Elutasított megközelítés: külön SPA, illetve a jóváhagyott terv közvetlen
  átírása. Az áthelyezés új tervelőnézethez vezet, amelyet a meglévő
  jóváhagyási szolgáltatás ismét validál. Ellenőrzés: a meglévő
  preview/approve API-tesztek és a Playwright újratervezési folyamat.
- A seed működését a `tests/test_demo_seed.py` ismételt futtatással, stabil
  adatszámokkal és más felhasználó rekordjainak megőrzésével ellenőrzi. Az
  aktív tervben rögzített teljesült/részleges demóalkalmak és a jövőbeli
  blokkok Compose adatbázis-ellenőrzéssel is igazolva lettek.
- A végső UI-ellenőrzés része volt a Ruff lint/formázás, Django system
  check, 46 unit/integration teszt, 1 Playwright E2E teszt, valamint az élő
  Compose login/CSS/JS HTTP-végpontok 200-as válasza és a demo dashboard
  renderelése. Ezek nem igazolják a Kubernetes/GitHub Actions release-t.
