# AI-becslés kiesése

1. Ellenőrizd az `AI_ESTIMATOR_ENABLED` és az endpoint beállítását titkok megjelenítése nélkül.
2. Vizsgáld a Prometheus `study_planner_ai_fallback_total` számlálóját.
3. Az alkalmazás 10 másodperces timeout után vagy invalid/eltérő válasznál a szabályalapú becslést tartja meg; a tanulástervezés ettől független.
4. Kapcsold ki `AI_ESTIMATOR_ENABLED=0` értékkel, ha szolgáltatói hiba tartós.
5. Ne kérj vagy írj naplóba API-kulcsot, teljes payloadot vagy feladatadatot. Visszakapcsolás előtt futtasd az AI unit/integration tesztet.
