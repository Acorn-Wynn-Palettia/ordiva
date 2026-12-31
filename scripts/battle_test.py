"""Black-box camera, AI and PvP checks. Use only with a fresh temporary game."""

import os
import shutil

from playwright.sync_api import expect, sync_playwright

SCALE = (900 - 85 - 119) / 803


def button(page, name):
    return page.get_by_role("button", name=name, exact=True)


def new(page, name, slot, seed=3, difficulty=None):
    button(page, "Worlds & saves").click()
    row = page.locator(".saveRow").nth(slot)
    expect(row).to_contain_text("Empty")
    row.get_by_role("button", name="New world").click()
    page.locator(".choice").filter(has_text=name).click()
    level = page.locator('select[aria-label="AI difficulty"]')
    if difficulty:
        expect(level).to_have_value("normal")
        assert level.locator("option").evaluate_all("os=>os.map(o=>o.value)") == [
            "easy",
            "normal",
            "hard",
        ]
        level.select_option(difficulty)
        size = page.locator('select[aria-label="Room size"]')
        seed_input = page.locator("dialog input[type=number]")
        seed_input.fill("3")
        expect(page.locator("dialog")).to_contain_text("Chain beacons across borders")
        expect(seed_input).to_have_value("3")
        size.select_option("63")
        expect(page.locator("dialog")).to_contain_text("higher relay fees")
        button(page, "Use compact map · 15×15 · seed 5").click()
        expect(size).to_have_value("15")
        expect(seed_input).to_have_value("5")
        expect(page.locator("dialog")).not_to_contain_text("Chain beacons across borders")
        expect(level).to_have_value(difficulty)
    else:
        expect(level).to_have_count(0)
    page.locator("dialog input[type=number]").fill(str(seed))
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
    new(page, "Rival colony", 2, seed=5, difficulty="easy")
    expect(page.locator(".mapBtn")).to_have_text("A2")
    page.locator(".mapBtn").click()
    expect(page.locator(".region.hostile")).to_contain_text("C2")
    expect(page.locator(".mapRoster .choice")).to_have_count(1)
    button(page, "Close").click()
    button(page, "Settings").click()
    expect(page.locator("dialog")).to_contain_text("Easy")
    button(page, "中文").click()
    expect(page.locator("dialog")).to_contain_text("简单")
    button(page, "关闭").click()
    expect(page.locator(".mission")).to_contain_text("摧毁 C2")
    for _ in range(3):
        button(page, "游戏速度").click()
    button(page, "运行").click()
    expect(page.locator(".outcome h2")).to_have_text("基地失守", timeout=180000)
    expect(page.locator(".outcome")).to_contain_text("对方获胜")
    page.reload()
    expect(page.locator(".outcome h2")).to_have_text("基地失守", timeout=60000)
    button(page, "关闭").click()
    button(page, "设置").click()
    button(page, "English").click()
    button(page, "Close").click()
    print("PASS seeded AI conquest through the UI, Chinese result and reload", flush=True)


def duel(host, browser, errors):
    new(host, "Player duel", 3, seed=5)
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

    def build(kind, x, y, card=None):
        guest.locator(f'[data-tool="{kind}"]').click()
        expect(guest.locator(".placement")).to_be_visible()
        if card:
            guest.locator(".placement select").select_option(card)
        tile(guest, x, y)
        expect(guest.locator(".placement")).not_to_be_visible()

    # Both clients can run at very different frame rates. Step to the same
    # tick on every runner so a roaming worker cannot occupy the build site.
    tick = 0

    def until(goal):
        nonlocal tick
        while tick < goal:
            tick += 1
            host.keyboard.press("Period")
            host.wait_for_function(
                "n => document.querySelector('.time b').textContent==='Tick '+n", arg=tick
            )
        expect(guest.locator(".time")).to_have_text(f"Tick {tick}")

    build("worker", -2, 0, "logger")
    expect(guest.locator("[data-item=credit] b")).to_have_text("327")
    expect(host.locator("[data-item=credit] b")).to_have_text("395")
    build("worker", -1, -1, "miner")
    until(16)
    build("forge", 1, 1, "foundry")
    until(66)
    build("beacon", -7, 1)
    build("barracks", -2, 1)
    build("colonist", -4, 0)
    until(102)
    tile(guest, -4, 0)
    expect(guest.locator(".inspector h2")).to_have_text("Colonizer")
    for preset, amount in (("metal", "64"), ("funds", "208")):
        guest.locator(".inspector select").select_option(preset)
        button(guest, "Load cargo").click()
        expect(guest.locator(".inspector")).to_contain_text(amount)
    guest.locator(".mapBtn").click()
    guest.locator(".mapRoster select").select_option("0,0")
    button(guest, "Move to flag").click()
    expect(guest.locator(".mapBtn")).to_have_text("B2")
    until(127)
    guest.locator(".inspector button").filter(has_text="Settle island").click()
    expect(guest.locator(".inspector progress").first).to_be_visible()
    until(139)
    expect(guest.locator("[data-item=chip] b")).to_have_text("0")
    expect(guest.locator("[data-item=credit] b")).to_have_text("163")
    guest.keyboard.press("Escape")
    build("beacon", -6, -1)
    guest.keyboard.press("ArrowRight")
    expect(guest.locator(".mapBtn")).to_have_text("C2")
    until(160)
    build("guard", -4, 1, "patrol")
    until(168)
    build("guard", -3, 0, "patrol")
    until(176)
    expect(guest.locator("[data-item=chip] b")).to_have_text("4")
    for x in (-4, -3):
        tile(guest, x, 0)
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
