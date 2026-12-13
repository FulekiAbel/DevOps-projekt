from datetime import timedelta
from time import time

import pytest
from django.utils import timezone
from playwright.sync_api import sync_playwright


@pytest.mark.django_db(transaction=True)
@pytest.mark.e2e
def test_registration_to_missed_session_and_replan(live_server):
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page()
        page.goto(live_server.url + "/login/")
        page.get_by_role("link", name="Regisztráció").click()
        page.get_by_label("E-mail-cím").fill(f"student-{int(time())}@example.invalid")
        page.get_by_label("Jelszó").fill("Fictional-Study-Password-2030!")
        page.get_by_role("button", name="Regisztráció").click()

        page.get_by_role("link", name="Tantárgy").click()
        page.get_by_label("Tantárgy neve").fill("Vizsgafelkészülés")
        page.get_by_role("button", name="Mentés").click()

        page.get_by_test_id("quick-task-create").click()
        page.get_by_label("Feladat neve").fill("Felkészülés a vizsgára")
        page.get_by_label("Tantárgy").select_option(label="Vizsgafelkészülés")
        page.get_by_label("Típus").select_option("exam")
        page.get_by_label("Nehézség").select_option("medium")
        page.get_by_label("Terjedelem").fill("2")
        page.locator("#id_due_date").fill((timezone.localdate() + timedelta(days=14)).isoformat())
        page.get_by_role("button", name="Mentés").click()

        page.get_by_role("link", name="Elérhetőség").click()
        for weekday in range(7):
            page.get_by_label("A hét napja").select_option(str(weekday))
            page.locator("#id_start_time").fill("09:00")
            page.locator("#id_end_time").fill("12:00")
            page.get_by_role("button", name="Idősáv hozzáadása").click()

        page.get_by_role("link", name="Áttekintés").click()
        page.get_by_role("button", name="Terv előnézete").click()
        assert page.get_by_text("Felkészülés a vizsgára").count() > 0
        page.get_by_role("button", name="Terv jóváhagyása").click()
        assert page.get_by_text("1. verzió").count() > 0

        page.get_by_role("button", name="Elmaradt").first.click()
        assert page.get_by_text("elavult").count() > 0
        page.get_by_role("button", name="Terv előnézete").click()
        page.get_by_role("button", name="Terv jóváhagyása").click()
        assert page.get_by_text("2. verzió").count() > 0
        browser.close()
