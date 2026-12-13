# Hallgatói felhasználói folyamatok

Az alábbi folyamatok a magyar Django-felületen végigjárhatók. A belépés utáni
oldalak a bejelentkezett tulajdonos adatait használják; a változtatások CSRF
védelemmel ellátott POST kérések.

## 1. Regisztráció, tantárgy, feladat és becslés

1. Nyisd meg a `/login/` oldalt, és válaszd a **Regisztráció** hivatkozást.
2. Adj meg egy egyedi e-mail-címet és a Django jelszóvalidátorának megfelelő
   jelszót. A sikeres regisztráció bejelentkeztet a hallgatói fiókba.
3. Az oldalsáv **Tantárgyak és feladatok** menüpontján keresztül hozz létre
   tantárgyat, majd feladatot; válaszd ki a feladattípust, nehézséget,
   terjedelmet és jövőbeli határidőt.
4. A rendszer szabályalapú kezdőbecslést ment. A **Becslések** oldalon
   kérhető opcionális AI-javaslat, de az értéket a hallgató külön menti el.
   AI nélkül is tovább lehet haladni.
5. Az **Áttekintés / Naptár** oldalon megjelenik az aktív feladat és a
   tantárgyhoz rendelt heti terhelés.

## 2. Elérhetőség, tervelőnézet, jóváhagyás és naptár

1. Az **Elérhetőség és beállítások** oldalon adj meg ismétlődő heti
   idősávokat, dátumkivételt, heti célt, napi maximumot és blokkhosszt.
2. Válaszd az **Új tervelőnézet** műveletet. A szabályalapú ütemező készít
   dátumhoz kötött alkalmakat, és a terv részletei mutatják a kockázatot,
   kapacitáshiányt és határidőnkénti összesítést. Az előnézet nem cseréli le
   az aktív tervet.
3. Tekintsd át a terv heti naptárát, majd a **Terv jóváhagyása** gombbal
   aktiváld. A jóváhagyás tranzakciós, és ismét ellenőrzi a jelenlegi
   feladatokat, elérhetőséget és kemény korlátokat.
4. A főoldali naptár hétléptetőivel válts hetet. A halvány háttér az
   elérhetőséget, a tantárgyszínű kártyák az alkalmakat mutatják; a
   szomszédos blokkok közötti 10 perces szünet külön jelölést kap.

## 3. Elmaradt vagy részleges alkalom és helyreállítás

1. A heti naptár egy jövőbeli tervezett kártyájára kattintva válaszd a
   **Teljesült**, **Részleges** vagy **Elmaradt** állapotot. Részleges
   alkalomnál add meg a tényleges perceket; elmaradtnál a rögzített idő nulla.
2. A rögzített előrehaladás nem jelöli automatikusan késznek a feladatot.
   Ha a feladat valóban befejeződött, azt külön erősítsd meg a feladatnál.
3. Az állapotváltozás elavulttá teszi a tervet. Válaszd az **Új
   tervelőnézet** műveletet; a korábbi terv megmarad, és az új verzió a
   hátralévő munka alapján készül.
4. Elutasítás vagy hibás/elavult preview esetén a korábbi aktív terv marad
   érvényben. Egy korábbi jóváhagyott terv **Újratervezés ebből** művelete
   is új, jelenlegi korlátokkal ellenőrzött előnézetet hoz létre; a régi
   verziót nem írja felül.
5. Opcionális AI-szolgáltatói hiba esetén a szabályalapú becslés marad
   használatban. Az üzemeltetői teendőket az
   [AI-kiesési runbook](runbooks/ai-outage.md) írja le.

## Automatizált böngészős bizonyíték

A `tests/e2e/test_main_flow.py` Playwright teszt egyetlen PostgreSQL-es
folyamatban ellenőrzi a regisztrációt, tantárgy és feladat létrehozását,
elérhetőség felvételét, tervelőnézetet és jóváhagyást, egy alkalom
elmaradtként rögzítését, majd az újratervezést és a második verzió
jóváhagyását. A teszt felhasználója és minden adata fiktív.
