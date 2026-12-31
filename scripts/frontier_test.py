"""Play the second guide through normal controls in a fresh data directory."""

import os
import shutil

from battle_test import button, tile
from playwright.sync_api import expect, sync_playwright


def play(p, out):
    loc = p.locator

    def click(name):
        button(p, name).click()

    def shot(name):
        p.mouse.move(1, 1)
        p.screenshot(path=out / (name + ".png"))

    def run_to(tick):
        click("Run")
        p.wait_for_function(
            "t => Number(document.querySelector('.time b').innerText.split(' ')[1]) >= t",
            arg=tick,
            timeout=45000,
        )
        click("Pause")
        expect(loc(".step")).to_be_enabled()

    def now():
        return int(loc(".time").inner_text().split()[-1])

    def step_exactly(count):
        # The last accelerated tick can still be in flight when Pause is clicked.
        # Use the paused step control and observe every committed reply before reloading.
        tick = now()
        for _ in range(count):
            click("Advance one tick")
            tick += 1
            expect(loc(".time")).to_have_text(f"Tick {tick}")
        return tick

    def build(key, kind, x, y, card=None):
        expect(loc(f'[data-tool="{kind}"] kbd')).to_have_text(key)
        p.keyboard.press(key)
        expect(loc(".placement")).to_be_visible()
        if card:
            loc(".placement select").select_option(card)
        tile(p, x, y)
        expect(loc(".placement")).not_to_be_visible()

    def guide(step):
        expect(loc(".questLine b")).to_have_text(f"{step} / 5")

    def world(slot):
        click("Worlds & saves")
        row = loc(".saveRow").nth(slot)
        expect(row).to_contain_text("Empty")
        row.get_by_role("button", name="New world").click()
        loc(".choice").filter(has_text="Tutorial 2").click()
        loc("dialog input[type=number]").fill("3")
        click("Start a new world")
        expect(loc(".time")).to_have_text("Tick 0")
        guide(1)

    world(1)
    for n in range(1, 6):
        guide(n)
        click("Skip")
    expect(loc(".mission h2")).to_have_text("Frontier")
    expect(loc(".mission")).to_contain_text("Home beacon 0 / 1")
    expect(loc(".warning")).to_contain_text("155")
    expect(loc("[data-item=credit] b")).to_have_text("395")
    world(2)
    build("1", "worker", -1, 0, "miner")
    build("1", "worker", -1, 2, "logger")
    for _ in range(3):
        click("Game speed")
    run_to(18)
    guide(2)
    build("3", "tower", 0, 1, "sentry")
    build("6", "forge", -3, 2, "foundry")
    run_to(36)
    loc("[data-item=chip]").click()
    click("Make 2 chips")
    run_to(68)
    build("8", "beacon", 7, 1)
    build("9", "colonist", 1, 0)
    tile(p, 1, 0)
    run_to(now() + 9)
    guide(3)
    click("Load cargo")
    expect(loc(".inspector")).to_contain_text("192")
    click("Give order")
    loc(".mapBtn").click()
    loc(".mapRoster select").select_option("1,0")
    click("Move to flag")
    run_to(now() + 21)
    loc(".inspector button").filter(has_text="Settle island").click()
    run_to(now() + 9)
    guide(4)
    expect(loc(".mapBtn")).to_have_text("C2")
    expect(loc("[data-item=wood] b")).to_have_text("6")
    p.keyboard.press("Escape")
    p.keyboard.press("ArrowLeft")
    expect(loc(".mapBtn")).to_have_text("B2")
    run_to(126)
    build("7", "barracks", 1, -1)
    build("2", "freighter", -2, 1)
    run_to(now() + 7)
    tile(p, 1, -1)
    click("Set up automatic training")
    expect(loc(".cardView h3")).to_have_text("Ranger reserve")
    expect(loc(".cardView")).to_contain_text("Train ranger")
    shot("training")
    loc(".cardView .primary").click()
    expect(loc(".ports")).to_contain_text("Ranger reserve")
    run_to(now() + 7)
    guide(5)
    click("World map")
    expect(loc(".mapRoster")).to_contain_text("Ranger")
    loc("dialog").get_by_role("button", name="Close", exact=True).click()
    print("PASS Frontier skips, colony, barracks order and commissioned ranger", flush=True)
    p.keyboard.press("Escape")
    tile(p, -2, 1)
    click("Set up automatic freight")
    click("New freight route")
    controls = loc(".routeFields select")
    expect(controls.nth(0)).to_have_value("0,0")
    expect(controls.nth(1)).to_have_value("1,0")
    controls.nth(0).select_option("1,0")
    expect(controls.nth(1)).to_have_value("0,0")
    controls.nth(1).select_option("1,0")
    controls.nth(2).select_option("chips")
    controls.nth(2).select_option("wood")
    loc(".routeFields input").first.fill("3")
    loc(".routeFields input").last.fill("12")
    shot("shipping")
    click("Save card")
    expect(loc(".cardView")).to_contain_text("B2 → C2")
    expect(loc(".cardView")).to_contain_text("keep 12")
    loc(".cardView .primary").click()
    expect(loc(".ports")).to_contain_text("New freight route")
    tick = step_exactly(4)
    guide(5)
    expect(loc(".inspector")).to_contain_text("Timber 3")
    expect(loc(".inspector")).to_contain_text("24 / 384")
    p.reload()
    expect(loc(".time")).to_have_text(f"Tick {tick}", timeout=60000)
    guide(5)
    step_exactly(19)
    expect(loc(".mission h2")).to_have_text("Frontier")
    p.keyboard.press("ArrowRight")
    expect(loc(".mapBtn")).to_have_text("C2")
    expect(loc("[data-item=wood] b")).to_have_text("9")
    print("PASS freight route edit, reload in transit and automatic delivery to C2", flush=True)
    p.keyboard.press("ArrowLeft")
    expect(loc(".mapBtn")).to_have_text("B2")
    p.keyboard.press("8")
    p.keyboard.press("ArrowLeft")
    expect(loc(".mapBtn")).to_have_text("A2")
    expect(loc(".board")).to_have_attribute("data-center", "-15.0000,0.0000")
    expect(loc(".placement")).to_be_visible()
    tile(p, 7, 0)
    expect(loc(".placement")).not_to_be_visible()
    step_exactly(5)
    tile(p, 7, 0)
    expect(loc(".inspector h2")).to_have_text("Beacon")
    expect(loc(".inspector")).to_contain_text("Linked to B2")
    expect(loc(".mission")).to_contain_text("Bases 2 / 2")
    expect(loc(".mission")).to_contain_text("Home beacon 1 / 1")
    shot("remote-relay")
    print("PASS beacon across border in A2, B2 pays, still two bases", flush=True)


def run(url, out):
    out.mkdir(parents=True, exist_ok=True)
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
        try:
            play(page, out)
        except Exception:
            print(
                page.locator(
                    ".time,.mission,.toast,.placement,.inspector,dialog"
                ).all_inner_texts(),
                flush=True,
            )
            page.screenshot(path=out / "last.png")
            raise
        finally:
            browser.close()
        assert not errors, errors
