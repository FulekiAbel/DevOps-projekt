Te vagy a repositoryban dolgozó senior full-stack és platformmérnök. A feladatod egy teljes, reprodukálható, dokumentált egyetemi projekt megvalósítása. Először vizsgáld át a repositoryt és a benne található AGENTS.md vagy más projektutasításokat. Őrizd meg a már meglévő, használható munkát; ne írj felül vagy törölj fájlokat indoklás nélkül.

Ne csak tervet vagy kódrészleteket adj: a repositoryban valósítsd meg a rendszert, futtasd a releváns ellenőrzéseket, javítsd a hibákat, és készítsd el a kért dokumentációt. A munka legyen szakaszokra bontva. Minden szakasz után futtasd annak tesztjeit, és csak működő állapotból folytasd. Ne hagyj üres implementációt, TODO-kat vagy kikapcsolt teszteket a kötelező funkciók helyén. Ha valódi akadály miatt valamit nem lehet befejezni, nevezd meg pontosan, és dokumentáld a legjobb működő alternatívát.

Ne kérj és ne használj valódi jelszót, API-kulcsot, tokent vagy más hozzáférési titkot. Ne helyezz titkot forráskódba, naplóba, dokumentációba, tesztfixture-be vagy AI-kérésbe. Használj kizárólag kitalált tesztadatokat és .env.example fájlt helyőrző értékekkel. Ne állítsd, hogy egy SLO vagy helyreállítási próba sikeres, amíg ténylegesen nem mértél róla eredményt.

# Projekt

Név: Tanulási terv és haladási asszisztens.

A rendszer több hallgató számára nyújt webes felületet és dokumentált API-t. Tantárgyakhoz tartozó vizsgák, beadandók és olvasási feladatok becsült munkaidejéből, határidejéből, nehézségéből, terjedelméből és a hallgató elérhetőségéből készít tanulási tervet.

A rendszer központi értéke a determinisztikus, határidő-központú, terhelést kiegyensúlyozó tervezés. Az AI csak opcionális időbecslés-finomító; az alkalmazás teljes főfolyamata AI nélkül is működik.

# Kötelező technológiai irány

- Python, Django és Django REST Framework.
- Django-sablonok és célzott JavaScript; ne hozz létre külön React-alkalmazást.
- PostgreSQL minden környezetben, helyi fejlesztéshez Docker Compose.
- API-dokumentáció OpenAPI formátumban.
- Playwright Python + pytest a böngészős végponttól végpontig teszthez.
- GitHub Actions a CI/CD-hez, GHCR a konténerképekhez.
- k3d helyi Kubernetes-klaszter, Helm chart és Argo CD.
- Elkülönített dev, staging, prod namespace-ek és környezeti konfigurációk. Mindegyik környezet saját, elkülönített adatbázis-adatot és hozzáférést használjon. A helyi erőforrásigényt tartsd mérsékelten; az adatbázis-szervert meg lehet osztani, de a környezetek adatbázisa és jogosultsága legyen külön.
- Sealed Secrets a Gitbe kerülő Kubernetes Secret-erőforrások titkosítására.
- Prometheus, Grafana, Loki és Grafana Alloy a metrikák, naplók, dashboardok és helyi riasztások kezelésére.
- IaC/configuration management célra a verziózott k3d-konfiguráció, Helm chart, Argo CD manifesztek és telepítési szkriptek szolgálnak. Ne vezess be felhős Terraform-konfigurációt; dokumentáld, hogy a telepítés helyi klaszterre készült.

Ahol egy eszköz vagy verzió kiválasztása szükséges, használj aktuális, támogatott és egymással kompatibilis verziókat, pineld a függőségeket, és dokumentáld a verziófrissítés módját. Ne válassz újabb szolgáltatást csak azért, hogy több eszköz legyen a projektben.

# Funkcionális követelmények

## Fiókok és adatelkülönítés

- E-mail-címmel és jelszóval történő regisztráció és belépés; nincs e-mail-megerősítés.
- Szerveroldali munkamenet biztonságos sütivel, kijelentkezés és CSRF-védelem.
- Belépési próbálkozásokat időkorlátosan korlátozd. Kezdő szabály legyen konfigurálható, például 5 hibás próbálkozás 15 percen belül után átmeneti várakozás; ne legyen végleges fiókzárolás.
- A felhasználó módosíthatja saját jelszavát. E-mailes jelszó-visszaállítás nem része az első változatnak.
- Minden adatbázis-lekérdezés és API-művelet a hitelesített felhasználóhoz kötött legyen. Másik felhasználó azonosítójának átadásával se lehessen hozzáférni idegen adathoz. Ezt API-tesztek igazolják.

## Tantárgyak és feladatok

- Tantárgyak létrehozása, listázása, módosítása és archiválása.
- Feladattípusok: vizsga, beadandó, olvasási feladat.
- Feladatmezők: tantárgy, típus, könnyű/közepes/nehezen besorolt nehézség, pozitív egész terjedelem, típushoz kötött mértékegység, dátum és opcionális határidő-időpont, aktuális állapot és jóváhagyott teljes időbecslés.
- Terjedelem egysége: vizsgánál témakör, beadandónál szó, olvasásnál oldal.
- Új vagy módosított feladat határideje nem lehet múltbeli. A validáció legyen backendben is érvényes, ne csak a böngészőben.
- Ha egy korábban aktív feladat határideje lejár, jelöld lejártként, de engedd a tanulás folytatását. A dátum automatikusan ne változzon.
- A lezárt feladatot a hallgató jelöli késznek. Minden alkalom teljesítése után ajánld fel a feladat lezárását, de ne zárd le automatikusan.
- Archiváláskor a korábbi terv- és teljesítési előzmények maradjanak meg.

## Becslés és AI-adapter

Készíts átlátható, konfigurálható szabályalapú kezdőbecslést a feladattípus, nehézség és terjedelem szerint. Az induló egységértékek heurisztikus alapértékek, ne állítsd róluk, hogy tudományosan igazoltak. Dokumentáld őket, és tedd módosítható konfigurációvá. Javasolt induló paraméterek:

- vizsga: 45 perc/témakör;
- beadandó: 90 perc/500 szó;
- olvasás: 5 perc/oldal;
- nehézségi szorzó: könnyű 0,8; közepes 1,0; nehéz 1,4;
- minimális becslés 25 perc; az eredményt kerekítsd használható egész percre.

A hallgató az egyedi feladat becslését mindig elfogadhatja vagy módosíthatja. A tényleges időket használd a személyes tempó becslésére:

- teljesült alkalomnál a tényleges idő megadása opcionális;
- részleges alkalomnál a tényleges idő kötelező;
- elmaradt alkalom tényleges ideje nulla;
- teljesült alkalom tényleges idő nélkül a tervezett idővel csökkenti a feladat hátralévő becslését, de nem számít mért személyes tempóadatnak;
- 3 hasonló lezárt feladat alatt ne alkalmazz személyes korrekciót; 3–4 adatnál kis, legalább 5 adatnál erősebb korrekciót használj;
- hasonlóságot típus, nehézség és normalizált terjedelem alapján határozd meg; szélsőséges egyedi értékek ne uralják a medián alapú becslést.

Az AI-adapter legyen cserélhető, külső HTTP API-t használhasson, de teszteléskor mock adapter fusson. Ne függjön tőle a tervező. Csak az alábbi strukturált adatokat küldje: típus, nehézség, terjedelem és aggregált korábbi tényleges idők. Ne küldjön felhasználóazonosítót, e-mail-címet, tantárgynevet, feladatcímet, leírást, hitelesítési adatot vagy tanulási jegyzetet.

- 10 másodperces kérési időkorlát, újrapróbálás nélkül.
- Az AI strukturált választ adjon: javasolt percek és rövid indoklás.
- Hibás, hiányos, nem numerikus, nem véges vagy az alapbecsléstől ±25%-nál jobban eltérő válasz esetén utasítsd el az AI-javaslatot, jelezd a fallbacket, és használd a szabályalapú becslést. Ne csonkítsd csendben a hibás értéket.
- Tárold az alapértéket, AI-javaslat státuszát/eredményét és a hallgató által elfogadott végső becslést; teljes promptot, API-kulcsot vagy nyers személyes adatot ne naplózz.
- .env.example tartalmazza a szükséges változóneveket helyőrző értékekkel. API-kulcs nélküli futtatás is legyen támogatott.

## Elérhetőség és tervkészítés

- Felhasználónként heti ismétlődő idősávok és dátumhoz kötött kivételek. Egy napi kivétel az adott nap teljes heti beosztását írja felül.
- Heti cél naptári hétre vonatkozzon, hétfőtől vasárnapig, Europe/Budapest időzónában. A Django használjon timezone-aware dátumokat; tárolás UTC-ben, megjelenítés helyi időben.
- A heti cél irányadó. A heti elérhetőségi idősávok és napi tanulási maximum kemény korlátok.
- Tanulási blokk állítható 25–120 perc között, 5 perces lépésekben. Az utolsó blokk lehet rövidebb. Két blokk között 10 perc szünetet kell hagyni; a szünet nem tanulási idő, de elfoglalja a naptári idősávot.
- A terv a rögzítés napjától készülhet, ha aznap még van használható szabad idősáv. Ha nincs, az első lehetséges jövőbeli idősávtól indul.
- A terv az összes aktív feladat határidejéig készül. Dátum-only határidő az adott helyi nap végének számít; a megadott pontos időpontot figyelembe kell venni.
- Tervfeladatok azonos bemenetből determinisztikus eredményt adjanak. Az AI ne osszon ki konkrét naptári időpontot.
- Kapacitás számításakor vedd figyelembe az ismétlődő idősávokat, dátumkivételeket, napi maximumot, blokkhosszt, szüneteket, a kezdőnapot és a határidőt.
- Határidőnként hasonlítsd össze az addig esedékes feladatok összes hátralévő munkáját az addig ténylegesen beosztható tanulási kapacitással. Ezzel jelezd a versengő feladatok összesített túlterhelését.
- A közelebbi, kisebb tartalékidejű határidő kapjon előnyt. Hasonló kockázatnál a hátralévő becsült idő arányában oszd el az alkalmakat. A szabad idősávok közül előnyben részesítheted a kevésbé terhelt napokat, de a prioritást és sorrendet determinisztikus szabály döntse el.
- Ha valami nem fér be, készíts részleges, de minden kemény időkorlátot betartó tervet. Mutasd a hiányzó órát/percet és kockázati szintet. A hallgató jóváhagyhatja ezt a kockázat tudatában; ne ütemezz automatikusan elérhetőségen kívülre vagy napi maximum felett.
- Kockázati küszöbök: negatív tartalék magas kockázat; nulla vagy egy blokkhossznál kisebb tartalék szűkös kockázat; legalább egy blokknál nagyobb tartalék alacsonyabb kockázat. A számszerű hiány mindig jelenjen meg.
- Tervelőnézet készítése nem módosíthatja az aktív tervet. Jóváhagyáskor tranzakcióban aktiválj új verziót; elutasításkor a korábbi aktív terv maradjon érvényben.
- Jóváhagyott tervverziókat őrizd meg. Régi terv visszaállítása új tervverziót hozzon létre. Ha a jelenlegi feladatok/elérhetőség miatt a régi beosztás már nem érvényes, jelezd és validáld újra; ne engedj kemény korlátot sértő tervet aktiválni.
- Kézi alkalom-áthelyezés megengedett, törlés nem. Az áthelyezés új tervelőnézet és jóváhagyás útján történjen.
- Tervet elavultnak jelölj, ha változik a feladat határideje, becslése, típusa/terjedelme, állapota, az elérhetőség, napi maximum, heti cél, blokkbeállítás vagy alkalom teljesítési állapota. Pusztán cím/megnevezés módosítása önmagában ne tegye elavulttá.

# Adatmodell

Készíts migrációkat és adatbázis-korlátokat legalább az alábbi entitásokhoz:

- Django User;
- Course;
- Task;
- WeeklyAvailabilityRule;
- AvailabilityException;
- PlannerSettings;
- EstimateRecord;
- PlanVersion;
- StudySession.

Kapcsold a felhasználói rekordokat a tulajdonosukhoz. Tervek és alkalmak legyenek verzióhoz kötve; korábbi verzió adatait ne írd át új jóváhagyáskor. A tervelőnézet státusza különbözzön az aktív és lecserélt tervtől. A jóváhagyás legyen tranzakciós, és ne legyen lehetséges két aktív terv azonos felhasználónál. Releváns inputváltozáskor az aktív terv megmaradjon, de stale jelzést kapjon.

# API és felület

Készíts reszponzív, magyar nyelvű webes felületet és dokumentált OpenAPI API-t. A kód- és adatbázis-azonosítók, változónevek legyenek angolul.

A fő API-erőforrások: auth, courses, tasks, planner settings, availability, estimates, plan previews, plan versions, study sessions. Minden endpointnál legyen bemenetvalidálás, jogosultság-ellenőrzés és következetes hibaválasz. Az API-dokumentáció mutasson példákat, de ne tartalmazzon valódi titkot.

A fő képernyők:

- regisztráció/belépés;
- dashboard: közelgő feladatok, lejárt/kockázatos feladatok, következő alkalmak és heti terhelés;
- tantárgyak és feladatok;
- elérhetőség és tervezési beállítások;
- AI/alapbecslés áttekintése és módosítása;
- tervelőnézet, kockázatok, jóváhagyás/elutasítás;
- tervelőzmények és visszaállítás;
- alkalom teljesült/részleges/elmaradt állapotának rögzítése.

Ne hozz létre a felhasználónak külső technikai függőségeket bemutató felületi szöveget. A hibák emberileg érthetőek legyenek.

# Tesztek és CI

Teszteld PostgreSQL-lel, ne SQLite-tal.

Legalább:

- unit tesztek becslési képletre, személyre szabási küszöbökre, kapacitásra, szünetre, napi maximumra, határidőre, részleges tervre és determinisztikus sorrendre;
- API/integrációs tesztek regisztrációra, hitelesített műveletekre, tervjóváhagyásra/verziózásra, AI-fallbackre, elavult tervre és többfelhasználós adatelkülönítésre;
- Playwright böngészős teszt: regisztráció → tantárgy/feladat létrehozása → terv előnézete → jóváhagyás → alkalom elmaradtként jelölése → újratervezés → jóváhagyás;
- helyreállítási teszt/eljárás tervverzió-visszaállításra és adatbázis-mentés visszatöltésére.

GitHub Actions kétlépcsős kaput használjon:

1. Pull requesten gyors lint/formázási, Django konfigurációs, unit- és API/integrációs tesztek.
2. Kiadás előtt PostgreSQL-es teljes tesztek, Playwright, build, biztonsági vizsgálatok és SBOM.

Ne hagyd, hogy sikertelen kötelező ellenőrzés után image kerüljön kiadásra. Tesztartefaktumok csak generált tesztadatokat tartalmazzanak.

# Artifact, titokkezelés és kiadások

- Konténerképet egyszer építs. GHCR-be pushold commit-azonosítóval és release verzióval.
- dev, staging, prod ugyanazt a pontos image digestet használja; ne építsd újra környezetenként.
- Kritikus sérülékenység blokkolja a kiadást; alacsonyabb súlyosságú találatok jelentésben maradnak. Használj karbantartott dependency-, container- és secret-scan eszközöket, pineld a CI action/tool verziókat, és dokumentáld a kivételkezelést.
- Készíts SBOM-ot minden kiadott image-hez, és tárold a kiadási artifactokhoz kapcsolva.
- CI után a Git desired state frissítse a dev image digestjét; Argo CD szinkronizáljon. staging és prod előléptetés jóváhagyott Git-változtatással történjen.
- Minden környezet konfigurációja Helm values fájlban legyen.
- Sealed Secrets csak generált fejlesztési/teszt titkokkal legyen demonstrálva. A titkosító kulcs ne kerüljön repositoryba; a kulcsmentés és helyreállítás lépéseit dokumentáld.
- Helyi fejlesztésnél titkok .env fájlban vagy helyi környezeti változóban lehetnek; .env legyen gitignore-ban, .env.example csak helyőrzőt tartalmazzon.

# CI/CD és IaC

- A k3d klasztert verziózott konfigurációval és egyértelmű bootstrap-szkripttel lehessen felépíteni.
- Helm és Argo CD deklaratív kívánt állapotot kezeljen Gitből.
- dev automatikusan frissülhessen sikeres CI és merge után. staging és prod előléptetés Gitben rögzített, jóváhagyott változtatás legyen.
- Rollback: korábbi image digestet visszaállító Git commit; Argo CD telepítse vissza.
- Adatbázis-migrációk legyenek visszafelé kompatibilisek: előbb additív mezők, régi mező későbbi eltávolítása.
- Kiadás előtt PostgreSQL pg_dump mentés készüljön. A mentés a k3d klaszteren kívüli, repositoryból kizárt helyi könyvtárba kerüljön; az utolsó három maradjon meg. Hozz létre használható backup- és restore-szkriptet, majd dokumentálj és ténylegesen próbálj ki restore-t tiszta adatbázisra.
- A k3d klaszter törlése és újjáépítése ne törölje a dokumentált backup fájlokat.

# Megfigyelhetőség

Használj könnyű, helyben futtatható konfigurációt:

- Prometheus: HTTP-kérések száma és hibaaránya, route-sablon szerinti válaszidő, tervgenerálás időtartama/eredménye, AI-fallbackek száma, sikertelen tervgenerálások;
- Grafana: API, planner, AI-fallback, adatbázis és klaszter-állapot dashboard;
- Alloy → Loki: strukturált alkalmazásnaplók, kereshető Grafanában;
- Grafana alert rules: lokális SLO-riasztások, külső e-mail/webhook nem szükséges.

Kerüld a magas kardinalitású vagy személyazonosító metric címkéket; soha ne használj user ID-t, e-mailt, feladatcímet vagy session tokent labelként. Logban belső nem közvetlen azonosító felhasználóazonosító, request ID, művelettípus, hibakód és általános státusz szerepelhet; jelszó, e-mail, token, feladatcím, tanulási tartalom, teljes kérés- vagy választörzs nem.

SLI/SLO:

- Érvényes API-kérések legalább 99%-a sikeres; a várt 4xx klienshibát különítsd el a szerverhibáktól.
- API válaszidő p95 legfeljebb 500 ms.
- Szabályalapú tervgenerálás p95 legfeljebb 2 másodperc. Az AI-várakozás külön metrikán legyen, mert külön időkorlátja 10 másodperc.
- Az ütemezési kemény korlátok megsértésének száma nulla; a plannernek érvénytelen tervet nem szabad jóváhagyhatóvá tennie.
- Készíts reprodukálható, szerény helyi terhelési próbát, dokumentáld a módszert és a tényleges mért eredményt. Ne állítsd, hogy SLO teljesült, ha nincs mérési bizonyíték.

# Dokumentáció és beadandó-bizonyítékok

Hozd létre és tartsd naprakészen:

- README.md: tiszta környezetű indítás, Compose, tesztek, k3d, GitOps-kiadás és hozzáférés a felülethez.
- docs/architecture.md: komponensek, adatfolyamok, domainmodell, API, döntések.
- docs/requirements.md: funkcionális/nem funkcionális követelmények és elfogadási feltételek.
- docs/decisions/: fontos technológiai döntések, alternatívák és indoklás.
- docs/runbooks/: telepítés, rollback, backup, restore, AI-kiesés, SLO-riasztás vizsgálata.
- docs/evidence/: tényleges CI-, scan-, SBOM-, dashboard-, terhelési és restore-próba eredmények vagy pontos reprodukciós lépések.
- docs/ai-usage.md: rövid döntési napló az AI-val támogatott fontos részekről, elfogadott/elutasított javaslatokról és konkrét ellenőrzésről. Ne tartalmazzon valós titkot vagy hozzáférési adatot.

# Megvalósítási szakaszok

1. Repository-felmérés, alkalmazásváz, függőség-rögzítés, Compose és alapdokumentáció.
2. Adatmodell, migrációk, hitelesítés, jogosultság- és adatelkülönítési tesztek.
3. Feladatbecslés, AI-adapter/fallback és unit tesztek.
4. Determinisztikus ütemező, kockázatok, előnézet, jóváhagyás, verziózás, session progress és restore.
5. Magyar webes felület, dokumentált API és Playwright fő/hibaútvonal-teszt.
6. GitHub Actions, GHCR, scan, SBOM, Helm, k3d, Argo CD és Sealed Secrets.
7. Prometheus/Grafana/Loki/Alloy, SLO-k, backup/restore próba és runbookok.
8. Végső ellenőrzés: teljes README alapján tiszta helyi indítás, összes kötelező teszt, security scan, SBOM, rollback- és restore-bizonyíték.

# Definition of Done

A projekt akkor kész, ha:

- tiszta környezetből a README alapján reprodukálható;
- regisztrációtól a jóváhagyott tervig futó böngészős folyamat tesztelt;
- elmaradt alkalom utáni újratervezés tesztelt;
- más felhasználó adatai nem érhetők el;
- az AI kikapcsolt/hibás állapotában is működik a fő folyamat;
- az ütemező minden kemény korlátot betart, és túlterhelést számszerűen jelez;
- CI blokkolja a hibás kiadást;
- image, scan riport és SBOM előáll;
- GitOps környezetek, digest-alapú előléptetés és Git rollback működik;
- adatbázis-backup és restore ténylegesen kipróbált;
- dashboard, naplózás, SLI/SLO-riasztások és AI-használati dokumentáció elkészült.

A végén adj rövid összefoglalót a megvalósított részekről, a futtatott ellenőrzésekről azok tényleges eredményével, a repository fontos belépési pontjairól és az esetlegesen fennmaradt, pontosan megnevezett akadályokról.