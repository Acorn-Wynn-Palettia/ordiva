"""Drive the cross-island and recipe paths in an empty save through visible UI."""

from playwright.sync_api import expect


def exercise(p, out, slot):
    loc = p.locator

    def click(name):
        p.get_by_role("button", name=name, exact=True).click()

    def tile(x, y):
        s = (900 - 85 - 119) / 803
        p.mouse.click(720 + (x - y) * 48 * s, 433 - 35 * s + (x + y) * 24 * s)

    def build(kind, x, y, card=None):
        loc(f'[data-tool="{kind}"]').click()
        expect(loc(".placement")).to_be_visible()
        if card:
            loc(".placement select").select_option(card)
        tile(x, y)
        expect(loc(".placement")).not_to_be_visible()

    def run_until(condition):
        click("Run")
        p.wait_for_function(condition, timeout=40000)
        click("Pause")
        expect(loc(".step")).to_be_enabled()

    def advance(n):
        before = int(loc(".time").inner_text().split()[-1])
        run_until(
            "() => +document.querySelector('.time b').innerText.split(' ')[1] >= " + str(before + n)
        )

    def shot(name):
        p.mouse.move(1, 1)
        p.wait_for_timeout(260)
        p.screenshot(path=out / (name + ".png"))

    click("Worlds & saves")
    row = loc(".saveRow").nth(slot)
    expect(row).to_contain_text("Empty")
    row.get_by_role("button", name="New world").click()
    loc(".choice").filter(has_text="Free build").click()
    loc("dialog input[type=number]").fill("3")
    click("Start a new world")
    expect(loc(".time")).to_have_text("Tick 0")
    build("worker", -1, 0, "miner")
    build("worker", -1, 2, "logger")
    for _ in range(3):
        click("Game speed")
    run_until("() => +document.querySelector('[data-item=wood] b').textContent>=8")
    # At 8× a pause may land on different ticks. (0, 2) is on the logger's
    # route in seed 3. Keep the foundry off that route without relaxing occupancy.
    build("forge", -3, 2, "foundry")
    run_until("""() => +document.querySelector('[data-item=alloy] b').textContent>=5 &&
      +document.querySelector('[data-item=wood] b').textContent>=20""")
    click("Materials lab")
    click("Register recipe")
    click("Automate")
    expect(loc(".recipeChoice")).to_have_value("Sun glass")
    loc(".ruleEdit").nth(1).locator("input").fill("2")
    shot("forge-editor")
    click("Save card")
    expect(loc(".cardView h3")).to_have_text("Stock Sun glass")
    expect(p.get_by_test_id("card-stock")).to_contain_text("B2")
    expect(loc(".cardView .rules")).to_contain_text("Sun glass")
    loc(".cardView .primary").click()
    expect(loc("dialog")).not_to_be_visible()
    before = int(loc(".time").inner_text().split()[-1])
    run_until(
        "() => +document.querySelector('.time b').innerText.split(' ')[1] >= " + str(before + 18)
    )
    click("Materials lab")
    expect(loc("dialog")).to_contain_text("Sun glass × 2")
    click("Recycle")
    expect(loc("dialog")).to_contain_text("Sun glass × 1")
    click("Close")
    click("Advance one tick")
    click("Materials lab")
    expect(loc("dialog")).to_contain_text("Sun glass × 2")
    shot("forge-stock")
    click("Close")
    print("PASS automatic foundry card, cap, recycle and automatic refill", flush=True)
    chips = loc("[data-item=chip] b")
    expect(chips).to_have_text("6")
    loc("[data-item=chip]").click()
    panel = loc(".resourceTip .chipWorks")
    expect(panel).to_contain_text("24 ticks per batch")
    expect(panel).to_contain_text("Stock limit 16")
    # The controlled checkbox updates only once the server or worker commits.
    panel.get_by_role("checkbox").click()
    expect(panel.get_by_role("checkbox")).to_be_checked()
    click("Make 2 chips")
    expect(panel.get_by_role("button")).to_be_disabled()
    expect(panel).to_contain_text("+2 chips in 24 ticks")
    expect(chips).to_have_text("6")
    shot("chip-batch")
    run_until("() => document.querySelector('[data-item=chip] b').textContent==='8'")
    build("beacon", 7, 1)
    build("colonist", 1, 0)
    tile(1, 0)
    expect(loc(".inspector h2")).to_have_text("Colonizer")
    expect(loc(".inspector")).to_contain_text("Under construction")
    expect(loc(".inspector button").filter(has_text="Give order")).to_have_count(0)
    advance(6)
    loc(".inspector select").select_option("third")
    click("Load cargo")
    expect(loc(".inspector")).to_contain_text("128")
    expect(chips).to_have_text("4")
    click("Map layers")
    click("Management network")
    shot("relay-route")
    click("Give order")
    loc(".mapBtn").click()
    loc("button.region").filter(has_text="C2").click()
    expect(loc(".mapBtn")).to_have_text("C2")
    expect(loc(".placement")).to_be_visible()
    p.keyboard.press("ArrowLeft")
    expect(loc(".mapBtn")).to_have_text("B2")
    loc(".mapBtn").click()
    loc(".mapRoster select").select_option("1,0")
    shot("expedition")
    click("Move to flag")
    expect(loc(".mapBtn")).to_have_text("C2")
    expect(loc(".inspector h2")).to_have_text("Colonizer")
    run_until("""() => document.querySelector('.inspector').innerText.includes('World (15, 1)')""")
    expect(loc(".inspector .details")).to_contain_text("Settle island")
    shot("colonizer-on-flag")
    loc(".inspector button").filter(has_text="Settle island").click()
    advance(8)
    expect(loc("[data-item=credit] b")).to_have_text("83")
    expect(chips).to_have_text("4")
    p.keyboard.press("Escape")
    build("worker", 0, 0)
    advance(3)
    loc(".mapBtn").click()
    new_hauler = loc(".mapRoster button").filter(has_text="Hauler").filter(has_text="C2")
    expect(new_hauler).to_have_count(1)
    new_hauler.click()
    expect(loc(".inspector")).to_contain_text("Home · C2")
    click("Port 0")
    expect(p.get_by_test_id("card-stock")).to_contain_text("C2")
    expect(p.get_by_test_id("card-stock")).to_contain_text("4")
    loc("dialog").get_by_role("button", name="Close", exact=True).click()
    click("Give order")
    tile(-1, 0)
    advance(1)
    loc(".inspector button").filter(has_text="Top up from C2").click()
    expect(loc(".inspector")).to_contain_text("48 / 48")
    expect(loc("[data-item=credit] b")).to_have_text("14")
    print(
        "PASS cross-room selection, arrows, flag dispatch, settlement, locator, local funding",
        flush=True,
    )
    clock = loc(".time").inner_text()
    click("Worlds & saves")
    with p.expect_download() as download:
        row.get_by_role("button", name="Export save").click()
    backup = out / "transfer.json"
    download.value.save_as(backup)
    assert 0 < backup.stat().st_size <= 1048576
    row.get_by_role("button", name="Import save").click()
    loc("dialog input[type=file]").set_input_files(str(backup))
    expect(p.get_by_role("button", name="Import save")).to_be_disabled()
    loc("dialog input[type=checkbox]").check()
    click("Import save")
    expect(loc("dialog")).not_to_be_visible()
    expect(loc(".time")).to_have_text(clock)
    p.reload()
    expect(loc(".time")).to_have_text(clock, timeout=60000)
    loc(".mapBtn").click()
    expect(new_hauler).to_have_count(1)
    click("Close")
    click("Materials lab")
    expect(loc("dialog")).to_contain_text("Sun glass × 2")
    click("Close")
    print(
        "PASS backup file download, confirmed restore, reload, expansion and custom stock",
        flush=True,
    )
    expect(chips).to_have_text("4")
    loc("[data-item=chip]").click()
    expect(panel.get_by_role("checkbox")).to_be_checked()
    loc("[data-item=chip]").click()
    loc("[data-tool=worker]").click()
    loc(".placement select").select_option("balance")
    shot("relay-placement")
    tile(7, -1)
    expect(loc(".placement")).not_to_be_visible()
    expect(chips).to_have_text("2")
    p.keyboard.press("ArrowRight")
    expect(chips).to_have_text("4")
    print("PASS timed chips, local stock, auto setting, home port, beacon relay", flush=True)


def coop(host, browser):
    """Host must have a fresh free build world. Do not log invitations or store guest credentials."""

    def click(page, name):
        page.get_by_role("button", name=name, exact=True).click()

    click(host, "Worlds & saves")
    click(host, "LAN co-op")
    host.locator(".coop input").fill("127.0.0.1")
    click(host, "Start hosting")
    url = host.locator(".lanLink").inner_text()
    code = host.locator(".inviteCode").inner_text()
    assert url.startswith("http://127.0.0.1:")
    guest = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-US")
    errors = []
    guest.on("pageerror", lambda err: errors.append(type(err).__name__))
    guest.set_default_timeout(12000)
    guest.goto(url)
    guest.locator(".joinBox input").fill(code)
    click(guest, "Join world")
    expect(guest.locator(".guestBadge")).to_be_visible()
    expect(host.locator(".inviteCode")).not_to_be_visible()
    click(host, "Close")
    click(guest, "Worlds & saves")
    expect(guest.locator(".saveRow")).to_have_count(0)
    click(guest, "Close")
    click(guest, "Decision cards")
    expect(guest.get_by_role("button", name="Model workshop")).to_have_count(0)
    click(guest, "Close")
    guest.locator("[data-tool=worker]").click()
    guest.locator(".placement select").select_option("miner")
    s = (900 - 85 - 119) / 803
    guest.mouse.click(720 - 48 * s, 433 - 35 * s - 24 * s)
    expect(guest.locator(".placement")).not_to_be_visible()
    expect(host.locator("[data-item=credit] b")).to_have_text("327")
    expect(host.locator("[data-item=chip] b")).to_have_text("12")
    click(host, "Advance one tick")
    expect(guest.locator(".time")).to_have_text("Tick 1")
    guest.reload()
    expect(guest.locator(".time")).to_have_text("Tick 1")
    guest.keyboard.press("Period")
    click(host, "Worlds & saves")
    click(host, "Stop hosting")
    expect(guest.locator(".loading")).to_contain_text("Cannot reach", timeout=16000)
    guest.close()
    click(host, "Close")
    expect(host.locator(".time")).to_have_text("Tick 1")
    assert not errors, errors
    print(
        "PASS two browser sessions, invitation, shared build, clock, reload and revocation",
        flush=True,
    )
