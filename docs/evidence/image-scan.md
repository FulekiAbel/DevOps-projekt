# Konténer-image scan és SBOM

Auditdátum: 2026-12-13. A vizsgált image a végleges, WhiteNoise-t is tartalmazó
Compose build helyi változata, nem GHCR-kiadás.

| Tétel | Eredmény |
|---|---|
| Image | `study-planner:audit-20261213-final` |
| Local image ID | `sha256:f810f0e92512455c535c7828f683c4297d0a673f4440f63658d5476a6a487c62` |
| Base image | `python:3.11.18-slim-trixie`, `python@sha256:7032841967d07aa3353905945dc186901c89b6b319c61425f4439f677a4a8a34` |
| Trivy | `0.58.2`, vulnerability és secret scanner |
| Syft | `1.18.1`, SPDX-2.3 JSON |
| Trivy OS package finding | 190: 47 HIGH, 59 MEDIUM, 68 LOW, 16 UNKNOWN |
| Trivy Python package finding | 0 |
| Összesített Trivy finding | 190: 0 CRITICAL, 47 HIGH, 59 MEDIUM, 68 LOW, 16 UNKNOWN |
| Secret finding | 0 |
| SPDX-csomagok | 110 |
| `pip-audit -r requirements.txt` | No known vulnerabilities found |

A findingek csomaghoz rendelt Trivy-találatok, nem egyedi CVE-k száma. A Dockerfile build közben `apt-get upgrade` műveletet futtat: a frissítés 8 Debian csomagot érintett, a korábbi scanhez képest az OS-találatok száma 248-ról 190-re csökkent. A végső scan az OS-csomagoknál nem jelölt további javított verziót. A 47 HIGH finding OS-csomagokból származik; nem CRITICAL besorolású. A `docs/` útvonal kizárása a `.dockerignore` fájlban biztosítja, hogy az auditriportok ne kerüljenek az alkalmazás runtime image-ébe.

Az előző image 1 CRITICAL találata `CVE-2026-144304` volt: a pip vendored `certifi 2026.6.17` tanúsítványcsomagját érintette; a Trivy javított verzióként `2026.10.18`-at jelzett. A runtime-ban nincs szükség pipre, setuptoolsre vagy wheelre, ezért a Docker build a függőségek telepítése után eltávolítja a build-only csomagolóeszközöket. A base image explicit, patch-szintű `python:3.11.18-slim-trixie` tagre váltott. A végső image aktív inventoryjában nincs pip, certifi, msgpack vagy urllib3; a friss Trivy scan 0 Python package findingot és 0 CRITICAL findingot adott. Nincs `.trivyignore`, finding nincs elrejtve. A friss SPDX 110 csomagot tartalmaz. A runtime függőség-audit `pip-audit -r requirements.txt` eredménye: `No known vulnerabilities found`. A végső image-ben futtatott Django check sikeres.

A képben futtatott `python manage.py check` kimenete:

```text
System check identified no issues (0 silenced).
```

## Reprodukció (Windows PowerShell)

A parancsokat a repository gyökeréből futtasd. A vizsgált build nem olvassa be a helyi `.env` fájlt; a Django checkhez csak egyszeri, kitalált fejlesztői kulcsot ad.

```powershell
$archive = Join-Path $env:TEMP 'study-planner-final-audit.tar'
docker compose build web
docker save --output $archive projektmunka-web
$repo = (Get-Location).Path
$temp = $env:TEMP
docker run --rm -v "${repo}:/work" -v "${temp}:/input" aquasec/trivy:0.58.2 image --input /input/study-planner-final-audit.tar --scanners vuln,secret --format json --output /work/docs/evidence/trivy-image-audit.json
docker run --rm -v "${repo}:/work" -v "${temp}:/input" anchore/syft:v1.18.1 scan docker-archive:/input/study-planner-final-audit.tar -o spdx-json=/work/docs/evidence/study-planner-audit.spdx.json
```

A mellékelt [Trivy JSON](./trivy-image-audit.json) a teljes scan-kimenet; a [SPDX SBOM](./study-planner-audit.spdx.json) a komponensleltár. A lokális `.tar` ideiglenes fájl, nem része a repositorynak.
