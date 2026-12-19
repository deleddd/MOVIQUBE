import os
import subprocess
import time
import uuid
from contextlib import contextmanager

import httpx
from psycopg import sql

from backend.database import connect

schema = "smoke_" + uuid.uuid4().hex


@contextmanager
def server():
    p = subprocess.Popen(
        [".venv/bin/uvicorn", "backend.main:app", "--port", "18011", "--no-access-log"],
        env=dict(
            os.environ,
            PGOPTIONS="-c search_path=" + schema,
        ),
    )
    try:
        with httpx.Client(base_url="http://127.0.0.1:18011/api/v1/") as c:
            for i in range(50):
                if p.poll() is not None:
                    raise RuntimeError("startup failed")
                try:
                    if c.get("projects").status_code == 401:
                        break
                except httpx.ConnectError:
                    pass
                time.sleep(0.1)
            yield c
    finally:
        p.terminate()
        p.wait()


with connect() as db:
    db.execute(sql.SQL("CREATE SCHEMA {}").format(sql.Identifier(schema)))
try:
    from playwright.sync_api import sync_playwright

    with server(), sync_playwright() as pw:
        browser = pw.chromium.launch(
            executable_path=os.getenv("CHROMIUM", "/usr/bin/chromium")
        )
        page = browser.new_page(viewport={"width": 1280, "height": 800})
        page.set_default_timeout(4000)
        page.on("pageerror", lambda e: print(e))
        page.goto("http://127.0.0.1:18011/")
        page.screenshot(path="/tmp/login.png")

        def click(action):
            page.locator(f'[data-action="{action}"]').click()

        def fill(key, value):
            page.locator(f'[name="{key}"]').fill(value)

        def submit():
            page.locator("dialog .primary").click()
            page.locator("dialog").wait_for(state="hidden")
            page.locator("#wait").wait_for(state="hidden")

        click("register")
        fill("username", "test")
        fill("password", uuid.uuid4().hex)
        page.locator("#auth .primary").click()
        click("project")
        fill("name", "Дом")
        submit()
        click("places")
        fill("name", "Квартира")
        submit()
        click("places")
        page.locator("[name=home]").select_option(index=1)
        fill("name", "Кухня")
        submit()
        page.set_viewport_size({"width": 390, "height": 844})
        click("newTask")
        fill("title", "Заказать машину")
        fill("due_date", "2020-05-04")
        submit()
        page.locator(".next").get_by_text("Заказать машину").wait_for()
        page.locator('[data-action="day"][data-id="2020-05-04"]').click()
        click("toggleTask")
        page.locator(".finished").wait_for()
        page.screenshot(path="/tmp/overview.png", full_page=True)
        click("inspectRooms")
        page.locator("dialog input[type=checkbox]").check()
        submit()
        page.get_by_text("Осмотреть комнату · Кухня").last.wait_for()
        click("inventory")
        page.get_by_role("button", name="+ Добавить вещь").click()
        fill("name", "Стол")
        page.locator("[name=room_id]").select_option(index=1)
        submit()
        click("decision")
        page.locator("[name=decision]").select_option("DONATE")
        submit()
        click("decision")
        click("advance")
        fill("details", "Иван")
        fill("scheduled_on", "2027-01-02")
        submit()
        page.reload()
        page.locator(".finished").wait_for()
        click("inventory")
        page.locator("#inventory .entry").wait_for()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        click("decision")
        page.get_by_text("Запланировано", exact=False).first.wait_for()
        click("advance")
        submit()
        click("decision")
        page.get_by_text("Передано", exact=False).first.wait_for()
        click("close")
        page.get_by_role("button", name="+ Добавить вещь").click()
        fill("name", "Лампа")
        submit()
        page.locator('[data-action="decision"]').last.click()
        page.locator("[name=decision]").select_option("KEEP")
        submit()
        click("packing")
        click("newbox")
        submit()

        def open_box():
            page.locator('#results [data-action="box"]').click()

        open_box()
        click("label")
        page.locator(".label img").wait_for()
        page.pdf(path="/tmp/label.pdf")
        click("close")
        open_box()
        click("assign")
        submit()
        ident = page.locator('#results [data-action="box"]').get_attribute("data-id")
        page.goto("http://127.0.0.1:18011/#box=" + ident)
        page.locator("dialog").get_by_text("Лампа", exact=False).wait_for()
        click("close")
        for stage in ["Упакована", "Погружена", "Доставлена", "Распакована"]:
            open_box()
            click("stage")
            submit()
            page.locator(".badge").filter(has_text=stage).wait_for()
        click("assistant")
        fill("question", "Где лампа?")
        page.locator("#ask .primary").click()
        page.locator(".answer p").filter(has_text="Лампа").wait_for()
        assert page.locator("#ask option[value=gpt]").is_disabled()
        page.set_viewport_size({"width": 390, "height": 844})
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        if os.getenv("TEST_QWEN"):
            fill("question", "Как подписать коробки при переезде?")
            page.locator("#ask .primary").click()
            page.locator(".answer b").filter(has_text="Qwen3 1.7B").wait_for(
                timeout=100000
            )
            assert page.locator(".answer p").last.inner_text().strip()
            print(page.locator(".answer p").last.inner_text()[:180])
        page.set_viewport_size({"width": 1280, "height": 800})
        if os.getenv("SCAN_PHOTO"):
            click("scans")
            click("newScan")
            click("pauseScan")
            page.get_by_text("Сеанс приостановлен").wait_for()
            click("pauseScan")
            page.locator("#wait").wait_for(state="hidden")
            page.locator("#files").set_input_files(
                [os.environ["SCAN_PHOTO"], os.environ["SCAN_VIDEO"]]
            )
            page.set_default_timeout(30000)
            page.locator('[data-action="reviewScan"]').nth(8).wait_for()
            page.locator("#scanResults article").filter(
                has_text="Чашка"
            ).first.get_by_role("button").click()
            assert page.locator("[name=name0]").input_value() == "Чашка"
            fill("name0", "Чашка для кофе")
            submit()
            page.locator("#scanResults article").filter(
                has_text="Чашка"
            ).first.get_by_role("button").click()
            click("linkScan")
            page.locator("[name=existing]").select_option(
                label="Чашка для кофе · Кухня"
            )
            submit()
            for remaining in range(7, 0, -1):
                page.locator('[data-action="reviewScan"]').nth(remaining - 1).click()
                click("rejectScan")
                submit()
            page.get_by_text("Все предложения проверены.").wait_for()
            click("inventory")
            assert page.locator("#inventory .entry").count() == 3
            page.get_by_text("Чашка для кофе", exact=False).wait_for()
            print("Scan browser OK")
        click("inventory")
        page.get_by_role("button", name="+ Добавить вещь").click()
        fill("name", "Кресло")
        submit()
        page.locator('[data-action="decision"]').last.click()
        page.locator("[name=decision]").select_option("SELL")
        submit()
        page.locator('[data-action="decision"]').last.click()
        click("listing")
        if os.getenv("TEST_QWEN"):
            click("generateListing")
            page.locator("#draftSuggestion p").wait_for(timeout=100000)
            suggestion = page.locator("#draftSuggestion p").inner_text()
            click("insertListing")
            assert (
                suggestion
                and page.locator("textarea[name=text]").input_value() == suggestion
            )
        fill("text", "Кресло")
        submit()
        page.locator('[data-action="decision"]').last.click()
        click("listing")
        assert page.locator("textarea[name=text]").input_value() == "Кресло"
        click("close")
        click("logout")
        page.locator("#auth").wait_for()
        browser.close()
        print("Web flow OK")
finally:
    with connect() as db:
        db.execute(sql.SQL("DROP SCHEMA {} CASCADE").format(sql.Identifier(schema)))
