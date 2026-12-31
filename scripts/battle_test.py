"""Black-box camera, AI and PvP checks. Use only with a fresh temporary game."""

import os
import shutil

from playwright.sync_api import expect, sync_playwright

SCALE = (900 - 85 - 119) / 803


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def new(page, name, slot):
    button(page, "Worlds & saves").click()
    row = page.locator(".saveRow").nth(slot)
    expect(row).to_contain_text("Empty")
    row.get_by_role("button", name="New world").click()
    page.locator(".choice").filter(has_text=name).click()
    page.locator("dialog input[type=number]").fill("3")
    button(page, "Start a new world").click()
    expect(page.locator("dialog")).not_to_be_visible(timeout=15000)
    expect(page.locator(".mission h2")).to_have_text(name)


def tile(page, dx, dy, zoom=1):
    page.mouse.click(
        720 + (dx - dy) * 48 * SCALE * zoom,
        433 - 35 * SCALE + (dx + dy) * 24 * SCALE * zoom,
    )


def drag(page, dx, dy):
    page.mouse.move(720, 400)
    page.mouse.down()
    page.mouse.move(720 + dx, 400 + dy, steps=6)
    page.mouse.up()


def camera(page):
    board = page.locator(".board")

    def count(n):
        page.wait_for_function(
            """n => document.querySelector('.board').dataset.rooms.split(' ').length===n""",
            arg=n,
        )

    new(page, "Free build", 1)
    expect(board).to_have_attribute("data-rooms", "0,0")
    drag(page, -6 * 48 * SCALE, -6 * 24 * SCALE)
    page.mouse.wheel(0, 65)
    count(2)
    before = board.get_attribute("data-center")
    button(page, "Zoom out").click()
    count(3)
    button(page, "Zoom out").click()
    count(4)
    assert board.get_attribute("data-center") == before
    button(page, "Recenter").click()
    expect(board).to_have_attribute("data-center", "0.0000,0.0000")
    page.mouse.move(720, 400)
    page.mouse.wheel(0, 750)
    expect(board).to_have_attribute("data-zoom", "0.4200")
    count(4)
    tile(page, 15, 1, 0.42)
    expect(page.locator(".inspector")).to_contain_text("World (15, 1)")
    expect(page.locator(".inspector h2")).to_have_text("Survey site")
    page.keyboard.press("Escape")
    drag(page, 0, 270)
    expect(page.locator(".mapBtn")).to_have_text("A1")
    count(4)
    assert set(board.get_attribute("data-rooms").split()) == {"-1,-1", "0,-1", "-1,0", "0,0"}
    before = board.get_attribute("data-center")
    page.mouse.wheel(0, -740)
    count(1)
    expect(board).to_have_attribute("data-rooms", "-1,-1")
    assert board.get_attribute("data-center") == before
    page.mouse.wheel(0, 900)
    expect(board).to_have_attribute("data-zoom", "0.4200")
    drag(page, 0, 240)
    expect(board).to_have_attribute("data-center", "-22.0000,-22.0000")
    count(4)
    page.set_viewport_size({"width": 390, "height": 844})
    expect(board).to_have_attribute("data-center", "-22.0000,-22.0000")
    page.set_viewport_size({"width": 1440, "height": 900})
    print(
        "PASS one to four islands, neighbor selection, seam, zoom anchor and world edge", flush=True
    )


def rival(page):
    new(page, "Rival colony", 2)
    expect(page.locator(".mapBtn")).to_have_text("A2")
    page.locator(".mapBtn").click()
    expect(page.locator(".region.hostile")).to_contain_text("C2")
    expect(page.locator(".mapRoster .choice")).to_have_count(1)
    button(page, "Close").click()
    button(page, "Settings").click()
    button(page, "中文").click()
    button(page, "关闭").click()
    expect(page.locator(".mission")).to_contain_text("摧毁 C2")
    for _ in range(3):
        button(page, "游戏速度").click()
    button(page, "运行").click()
    expect(page.locator(".outcome h2")).to_have_text("基地失守", timeout=100000)
    expect(page.locator(".outcome")).to_contain_text("对方获胜")
    page.reload()
    expect(page.locator(".outcome h2")).to_have_text("基地失守", timeout=60000)
    button(page, "关闭").click()
    button(page, "设置").click()
    button(page, "English").click()
    button(page, "Close").click()
    print("PASS seeded AI conquest through the UI, Chinese result and reload", flush=True)


def duel(host, browser, errors):
    new(host, "Player duel", 3)
    expect(host.locator(".step")).to_be_disabled()
    button(host, "Invite opponent").click()
    button(host, "Internet").click()
    host.locator(".coop select").select_option("proxy")
    expect(host.locator(".coop")).to_contain_text("127.0.0.1")
    button(host, "Cancel").click()
    button(host, "LAN duel").click()
    host.locator(".coop input").fill("127.0.0.1")
    button(host, "Start hosting").click()
    url = host.locator(".lanLink").inner_text()
    assert url.startswith("http://127.0.0.1:")
    code = host.locator(".inviteCode").inner_text()
    guest = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-US")
    guest.on("pageerror", lambda e: errors.append(type(e).__name__))
    guest.set_default_timeout(16000)
    guest.goto(url)
    expect(guest.locator(".joinBox")).to_contain_text("opposing colony")
    guest.locator(".joinBox input").fill(code)
    button(guest, "Join world").click()
    expect(guest.locator(".mapBtn")).to_have_text("C2")
    expect(host.locator(".inviteCode")).not_to_be_visible()
    button(host, "Close").click()
    expect(host.locator(".mapBtn")).to_have_text("A2")
    expect(host.locator(".step")).to_be_enabled()
    button(guest, "Decision cards").click()
    expect(guest.locator(".tabs")).not_to_contain_text("Model workshop")
    button(guest, "Close").click()

    def build(kind, card, x, y):
        guest.locator(f'[data-tool="{kind}"]').click()
        guest.locator(".placement select").select_option(card)
        tile(guest, x - 15, y)
        expect(guest.locator(".placement")).not_to_be_visible()

    build("worker", "logger", 13, 0)
    expect(guest.locator("[data-item=credit] b")).to_have_text("327")
    expect(host.locator("[data-item=credit] b")).to_have_text("395")
    for tick in range(1, 13):
        button(host, "Advance one tick").click()
        expect(host.locator(".time")).to_have_text(f"Tick {tick}")
    expect(guest.locator(".time")).to_have_text("Tick 12")
    expect(guest.locator("[data-item=wood] b")).to_have_text("8")
    for x, y in ((13, 1), (14, 0), (15, 0)):
        build("guard", "patrol", x, y)
    expect(guest.locator("[data-item=chip] b")).to_have_text("6")
    for x, y in ((13, 1), (14, 0), (15, 0)):
        tile(guest, x - 15, y)
        expect(guest.locator(".inspector h2")).to_have_text("Ranger")
        guest.locator(".mapBtn").click()
        button(guest, "Assault A2").click()
        expect(guest.locator(".mapBtn")).to_have_text("A2")
        expect(guest.locator("[data-item=credit] b")).to_have_text("?")
        expect(guest.locator("[data-item=chip] b")).to_have_text("?")
        guest.keyboard.press("Escape")
        for _ in range(2):
            guest.keyboard.press("ArrowRight")
        expect(guest.locator(".mapBtn")).to_have_text("C2")
    for _ in range(3):
        button(host, "Game speed").click()
    button(host, "Run").click()
    expect(host.locator(".outcome h2")).to_have_text("Base lost", timeout=45000)
    expect(guest.locator(".outcome h2")).to_have_text("Victory", timeout=16000)
    expect(guest.locator(".outcome")).to_contain_text("enemy capital")
    button(host, "Close").click()
    button(host, "Worlds & saves").click()
    button(host, "Stop hosting").click()
    expect(guest.locator(".loading")).to_contain_text("Cannot reach", timeout=16000)
    guest.close()
    print(
        "PASS two independent players, real paid assault orders, opposite results, revocation",
        flush=True,
    )


def run(url, *, desktop):
    errors = []
    with sync_playwright() as pl:
        browser = pl.chromium.launch(
            executable_path=os.getenv("CHROMIUM") or shutil.which("chromium")
        )
        page = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-US")
        page.set_default_timeout(16000)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.goto(url)
        expect(page.locator(".board")).to_be_visible(timeout=60000)
        camera(page)
        rival(page)
        if desktop:
            duel(page, browser, errors)
        browser.close()
        assert not errors, errors
