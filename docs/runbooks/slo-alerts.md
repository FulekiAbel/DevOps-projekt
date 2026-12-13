# SLO-riasztás vizsgálata

- HTTP 5xx riasztás: bontsd le a Prometheus route-sablon és státusz címkéit; a várt 4xx klienshibát ne számítsd szerverhibának.
- API p95: vizsgáld a `study_planner_http_request_duration_seconds` histogramot. PII vagy user ID ne kerüljön címkébe.
- Planner p95: külön mérd a `study_planner_plan_generation_seconds` értéket; az AI legfeljebb 10 másodperces várakozása külön történet.
- AI-várakozás: a `study_planner_ai_request_duration_seconds` histogram kizárólag az adapter hívását méri.
- Planner-hibák és kemény korlátok: vizsgáld a `study_planner_plan_generation_failures_total` és `study_planner_plan_constraint_violations_total` számlálókat; minden korlát-sértés riasztást igényel.
- Planner hard-constraint hiba: vizsgáld a terv snapshotot és inputot; ne engedélyezz elérhetőségen kívüli vagy napi maximum feletti alkalmat.
- AI fallback: nézd a fallback státuszt aggregáltan, ne keresd vissza promptot vagy személyes adatot.
- Cluster/DB: vizsgáld readiness, PostgreSQL állapot, PVC-k és Loki/Grafana/Prometheus scrape health.

Dashboard konfiguráció: `deploy/observability/grafana/`. Alert szabályok helyben futnak, külső webhook nélkül.
