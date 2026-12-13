# GitOps rollback

1. Állapítsd meg a hibás release pontos digestjét és az előző, ismert image digestet a GHCR/CI artifactból.
2. Hozz létre review-zott Git-változtatást a célkörnyezet `deploy/helm/values-<env>.yaml` fájljában, az előző digest visszaállításával.
3. Merge után várd meg az Argo CD reconcile és a pod readiness eredményét.
4. Ellenőrizd az API health/metrics végpontot és a migrációk kompatibilitását az előző app verzióval.
5. Ha visszagörgetés előtt schema-változás történt, ne futtass destruktív reverse migrációt; kövesd a backup/restore runbookot.

Az image digestet környezetenkénti újraépítés helyett kell előléptetni. Ezt az eljárást a repositoryban még nem lehetett tényleges k3d klaszteren kipróbálni, ha a szükséges helyi eszközök hiányoznak.
