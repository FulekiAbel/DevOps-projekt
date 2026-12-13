# ADR 0001: Helyi PostgreSQL és GitOps célplatform

- Állapot: elfogadva.
- Döntés: Django moduláris monolit PostgreSQL-lel; Compose a fejlesztéshez, k3d/Helm/Argo CD a helyi Kubernetes-demóhoz.
- Indok: a domain tranzakciós, tulajdonoshoz kötött adatokkal és egyetlen determinisztikus ütemezővel működik. Külön szolgáltatások vagy frontend alkalmazás nem adnak szükséges képességet.
- Alternatívák: SQLite elutasítva, mert a követelmény PostgreSQL-integrációt és adatbázis-korlátokat ír elő; React elutasítva, mert a Django sablonos felület elég; felhős Terraform elutasítva, mert csak helyi k3d telepítés a cél.
- Következmény: minden CI és integrációs teszt PostgreSQL-t használ. Fejlesztői Compose adatok és Kubernetes titkok nem kerülhetnek verziókezelésbe.
