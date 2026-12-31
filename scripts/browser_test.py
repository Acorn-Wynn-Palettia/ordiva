"""Black-box checks driven through Ordiva's visible controls in Chromium.

Use a fresh launcher data directory. The script creates a save in an EMPTY
slot, and intentionally refuses an already-played campaign.
"""

import argparse
import json
import os
import shutil
from pathlib import Path
from urllib.parse import urlsplit

from feedback_test import coop, exercise
from playwright.sync_api import expect, sync_playwright


def shortcut_checks(p, cell, click):
    """Prove that build swaps, actions and card bindings survive a reload independently."""
    loc = p.locator
    keys = loc(".buildTool kbd")
    expect(keys).to_have_text(list("123456"))
    expect(loc("[data-tool=barracks], [data-tool=guard]")).to_have_count(0)
    click("Decision cards")
    click("Card shortcuts")
    digit = loc('select[aria-label="Shortcut key"]')
    card = loc('select[aria-label="Shortcut card"]')
    digit.select_option("5")
    card.select_option("logger")
    click("Build")
    miner = loc('select[aria-label="Miner"]')
    miner.select_option("2")
    expect(loc('select[aria-label="Forester"]')).to_have_value("1")
    click("Actions")
    loc('select[aria-label="Give order"]').select_option("J")
    click("Close")
    p.reload()
    p.wait_for_selector(".board", timeout=45000)
    expect(keys).to_have_text(list("213456"))
    p.keyboard.press("1")
    expect(loc(".placement select")).to_have_value("logger")
    p.keyboard.press("Escape")
    cell(-1, 0)
    expect(loc(".inspector h2")).to_have_text("Hauler")
    p.keyboard.press("j")
    expect(loc(".placement")).to_be_visible()
    p.keyboard.press("Escape")
    p.keyboard.press("k")
    expect(miner).to_have_value("2")
    click("Reset this tab")
    click("Actions")
    expect(loc('select[aria-label="Give order"]')).to_have_value("J")
    click("Reset this tab")
    click("Card shortcuts")
    digit.select_option("5")
    expect(card).to_have_value("logger")
    click("Close")
    expect(keys).to_have_text(list("123456"))
    print(
        "PASS shortcut editor, key swap, remapped order, persistence and scoped resets", flush=True
    )


def modal_drag(p):
    """Release outside a field must keep the editor, draft and selection alive."""

    def click(name):
        p.get_by_role("button", name=name, exact=True).click()

    panel = p.locator("dialog")
    click("Materials lab")
    field = panel.locator("input").first
    field.fill("Solar quartz")
    field.select_text()
    p.keyboard.press("ArrowLeft")
    box = field.bounding_box()
    p.mouse.move(box["x"] + 13, box["y"] + 12)
    p.mouse.down()
    p.mouse.move(1410, 445, steps=6)
    p.mouse.up()
    expect(panel).to_be_visible()
    expect(field).to_have_value("Solar quartz")
    for event in ("pointercancel", "blur"):
        p.mouse.move(18, 405)
        p.mouse.down()
        if event == "blur":
            p.evaluate("window.dispatchEvent(new Event('blur'))")
        else:
            panel.dispatch_event(event, {"pointerId": 1})
        p.mouse.up()
        expect(panel).to_be_visible()
    p.mouse.click(23, 410)
    expect(panel).not_to_be_visible()
    click("Decision cards")
    click("Model workshop")
    draft = panel.locator("textarea:not([readonly])").first
    draft.fill("unfinished card")
    draft.scroll_into_view_if_needed()
    box = draft.bounding_box()
    p.mouse.move(box["x"] + 20, box["y"] + 13)
    p.mouse.down()
    p.mouse.move(1430, 800, steps=8)
    p.mouse.up()
    expect(draft).to_have_value("unfinished card")
    p.keyboard.press("Escape")
    expect(panel).not_to_be_visible()
    click("Materials lab")
    p.keyboard.press("Escape")
    expect(panel).not_to_be_visible()
    click("Materials lab")
    panel.get_by_role("button", name="Close", exact=True).click()
    expect(panel).not_to_be_visible()
    print("PASS input drag, cancelled press, blur, backdrop, Escape and close", flush=True)


def run(url, out, full, headless, *, desktop=None):
    out.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pl:
        chromium = os.getenv("CHROMIUM") or shutil.which("chromium")
        browser = pl.chromium.launch(executable_path=chromium, headless=headless)
        p = browser.new_page(viewport={"width": 1440, "height": 900}, locale="en-US")
        errors, requests = [], set()
        p.on("pageerror", lambda e: errors.append(str(e)))
        p.on(
            "console",
            lambda m: errors.append(m.text) if m.type == "error" else None,
        )
        p.on("request", lambda r: requests.add(urlsplit(r.url).hostname))
        p.set_default_timeout(16000)
        p.goto(url)
        try:
            p.wait_for_selector(".board, .loading button", timeout=45000)
            if p.locator(".loading button").count():
                raise AssertionError(p.locator(".loading").inner_text()[:180])
        except Exception:
            print("Startup diagnostics", urlsplit(url).scheme, flush=True)
            for msg in errors[:5]:
                print("Browser error", msg[:280], flush=True)
            raise
        p.evaluate("document.fonts.ready")
        expect(p.locator(".time")).to_have_text("Tick 0")
        loc = p.locator

        def click(label):
            p.get_by_role("button", name=label, exact=True).click()

        def shot(name):
            p.mouse.move(2, 2)
            p.wait_for_timeout(240)
            p.screenshot(path=out / (name + ".png"))

        def cell(x, y):
            # Tap the ground center, never a private state or engine API.
            s = (900 - 85 - 119) / 803
            p.mouse.click(
                720 + (x - y) * 48 * s, 85 + (900 - 85 - 119) / 2 - 35 * s + (x + y) * 24 * s
            )

        def build(tool, x, y, card=None):
            loc('[data-tool="' + tool + '"]').click()
            expect(loc(".placement")).to_be_visible()
            if card:
                expect(loc(".placement select")).to_have_value(card)
            cell(x, y)
            expect(loc(".placement")).not_to_be_visible()

        def speed(n=3):
            for _ in range(n):
                click("Game speed")
            expect(loc(".speed")).to_have_text("8×")

        def goal(n, timeout=16000):
            expect(loc(".questLine b")).to_have_text(f"{n} / 7", timeout=timeout)

        def halt():
            click("Pause")
            p.wait_for_timeout(240)

        def credits():
            return int(loc('[data-item="credit"] b').inner_text().replace(",", ""))

        def start():
            click("Run")

        def record(msg):
            print(f"{msg}   {loc('.time').inner_text()}   credits={credits()}", flush=True)

        shot("first-light")
        shortcut_checks(p, cell, click)
        modal_drag(p)
        click("Advance one tick")
        expect(loc(".time")).to_have_text("Tick 1")
        speed()
        start()
        goal(2)
        halt()
        assert credits() > 285
        record("PASS collected and unloaded")
        build("logger", 0, -1, "logger")
        start()
        goal(3)
        halt()
        assert int(loc('[data-item="wood"] b').inner_text()) >= 4
        record("PASS produced timber")
        expect(loc('[data-tool="tower"] .toolTip')).to_contain_text("within 5 tiles")
        expect(loc('[data-tool="wall"] .toolTip')).to_contain_text("blocks enemy fire")
        build("tower", 1, 0, "sentry")
        start()
        goal(4)
        halt()
        cell(1, 0)
        expect(loc(".inspector")).to_contain_text("within 5 tiles")
        p.keyboard.press("Escape")
        record("PASS wall cover hint and five-tile sentry range before and after construction")
        build("forge", 1, 1, "foundry")
        start()
        goal(5)
        goal(6)
        halt()
        record("PASS forged three alloy")
        expect(loc(".mission h2")).to_have_text("Light the beacon")
        if credits() < 95 or int(loc('[data-item="wood"] b').inner_text()) < 4:
            start()
            p.wait_for_function("""() => +document.querySelector('[data-item=credit] b').textContent>=150
              && +document.querySelector('[data-item=wood] b').textContent>=8""")
            halt()
        build("beacon", -1, 1)
        start()
        goal(7)
        halt()
        shot("settlement")
        record("PASS beacon after alloy without registering a recipe")
        start()
        expect(loc(".warning")).to_contain_text("Raid in progress", timeout=9000)
        halt()
        shot("raid")
        start()
        expect(loc("dialog .outcome h2")).to_have_text("Beacon online", timeout=90000)
        expect(loc(".outcome .stats b").last).to_have_text("6")
        shot("won")
        click("Next tutorial · Frontier")
        expect(loc(".choice[aria-pressed=true]")).to_contain_text("Tutorial 2")
        expect(loc("dialog input[type=checkbox]")).to_have_count(0)
        expect(p.get_by_role("button", name="Start a new world")).to_be_enabled()
        p.keyboard.press("Escape")
        click("Expedition report")
        click("Keep building")
        # Reload only after the saved command has returned. The tick itself
        # does not change when the campaign switches from won to endless.
        expect(loc("dialog .outcome")).not_to_be_visible()
        expect(loc(".mission h2")).to_have_text("Afterglow")
        record("PASS three waves and victory")
        tick = loc(".time").inner_text()
        p.reload()
        p.wait_for_selector(".board", timeout=45000)
        expect(loc(".time")).to_have_text(tick)
        expect(loc(".mission h2")).to_have_text("Afterglow")
        expect(loc("dialog .outcome")).not_to_be_visible()
        click("Advance one tick")
        expect(loc(".time")).to_have_text(f"Tick {int(tick.split()[-1]) + 1}")
        record("PASS persisted after reload and advanced in Afterglow")
        if full:
            click("Decision cards")
            click("Model workshop")
            prompt = loc(".workshop textarea").first.input_value()
            assert '"worker"' in prompt and "JSON" in prompt and "always" in prompt
            sample = {
                "name": "Reserve",
                "target": "worker",
                "rules": [
                    {"when": "lowFunds", "n": 100, "do": "mine"},
                    {"when": "always", "n": 0, "do": "fell"},
                ],
            }
            loc(".workshop textarea").last.fill(json.dumps(sample))
            click("Import")
            expect(loc(".cardView h3")).to_have_text("Reserve")
            click("Edit a copy")
            loc(".modalBody input[maxlength='32']").fill("Island route")
            click("Add condition")
            click("Save card")
            expect(loc(".cardView h3")).to_have_text("Island route")
            shot("cards")
            click("Close")
            cell(0, 0)
            expect(loc(".inspector h2")).to_have_text("Base")
            before = int(loc('[data-item="chip"] b').inner_text())
            click("Port 1")
            loc("dialog select").first.select_option("worker")
            loc(".cardList button").filter(has_text="Reserve").click()
            loc(".cardView button.primary").click()
            expect(loc('[data-item="chip"] b')).to_have_text(str(before - 2))
            expect(loc(".ports")).to_contain_text("Reserve")
            click("Close")
            record("PASS import, edit, paid install")
            click("Worlds & saves")
            loc(".saveRow").nth(1).get_by_role("button", name="New world").click()
            expect(loc('select[aria-label="Room size"]')).to_have_count(0)
            loc(".choice").filter(has_text="Frontier").click()
            loc("dialog input[type=number]").fill("41")
            expect(loc("dialog")).to_contain_text("Chain beacons across borders")
            expect(loc("dialog input[type=number]")).to_have_value("41")
            click("Use compact map · 15×15 · seed 3")
            expect(loc("dialog input[type=number]")).to_have_value("3")
            loc(".choice").filter(has_text="Free build").click()
            size = loc('select[aria-label="Room size"]')
            assert size.locator("option").evaluate_all("os=>os.map(o=>o.value)") == [
                "15",
                "31",
                "63",
                "127",
            ]
            size.select_option("31")
            expect(loc("dialog")).to_contain_text("higher relay fees")
            click("Use compact map · 15×15 · seed 3")
            expect(size).to_have_value("15")
            expect(loc("dialog input[type=number]")).to_have_value("3")
            size.select_option("127")
            expect(loc("dialog")).to_contain_text("Relays reach 8 tiles")
            click("Start a new world")
            expect(loc(".time")).to_have_text("Tick 0")
            expect(loc(".buildTool kbd")).to_have_text(list("123456789"))
            click("Settings")
            click("Build, unit & card shortcuts")
            click("Card shortcuts")
            loc('select[aria-label="Shortcut key"]').select_option("5")
            expect(loc('select[aria-label="Shortcut card"]')).to_have_value("logger")
            click("Close")
            p.keyboard.press("1")
            expect(loc(".placement select")).to_have_value("")
            loc(".placement select").select_option("miner")
            click("Cancel")
            loc("[data-tool=guard]").click()
            expect(loc(".placement select")).to_have_value("")
            assert loc(".placement select option[value='miner']").count() == 0
            click("Cancel")
            click("World map")
            assert loc("button.region").count() == 9
            loc(".region").filter(has_text="C2").click()
            expect(loc(".mapBtn")).to_have_text("C2")
            click("World map")
            loc(".region").filter(has_text="B2").click()
            click("Decision cards")
            expect(loc(".cardList")).to_contain_text("Island route")
            click("Close")
            record("PASS new unconfigured world, map and shared cards")
            board = loc(".board")
            p.mouse.move(720, 430)
            p.mouse.wheel(0, 2800)
            p.wait_for_function("()=>Number(document.querySelector('.board').dataset.zoom)<0.051")
            p.wait_for_function(
                "()=>document.querySelector('.board').dataset.rooms.split(' ').length===4"
            )
            shot("large-overview")
            p.mouse.move(720, 430)
            p.mouse.down()
            p.mouse.move(460, 305, steps=6)
            p.mouse.up()
            expect(loc(".mapBtn")).to_have_text("C2")
            center = board.get_attribute("data-center")
            p.mouse.wheel(0, -2300)
            p.wait_for_function("()=>Number(document.querySelector('.board').dataset.zoom)>1")
            expect(board).to_have_attribute("data-rooms", "1,0")
            expect(board).to_have_attribute("data-center", center)
            click("Recenter")
            expect(board).to_have_attribute("data-center", "127.0000,0.0000")
            p.mouse.move(720, 403)
            expect(loc(".coords")).to_contain_text("(127, 0)")
            expect(loc(".coords")).to_contain_text("(0, 0)")
            p.keyboard.press("ArrowLeft")
            expect(board).to_have_attribute("data-center", "0.0000,0.0000")
            record("PASS 127x127 zoom, pan, room switch and local coordinates")
            if desktop is None:
                # The standalone build can also be served via HTTP during testing.
                click("Worlds & saves")
                desktop = bool(p.get_by_role("button", name="LAN co-op").count())
                click("Close")
            if desktop:
                coop(p, browser)
            click("Worlds & saves")
            loc(".saveRow").nth(2).get_by_role("button", name="New world").click()
            loc("dialog input[type=number]").fill("3")
            click("Start a new world")
            for n in range(1, 8):
                goal(n)
                click("Skip")
            expect(loc(".mission h2")).to_have_text("Explore the island")
            build("logger", 1, 0, "logger")
            for _ in range(3):
                click("Advance one tick")
            expect(loc(".time")).to_have_text("Tick 3")
            cell(-3, 0)
            expect(loc(".inspector h2")).to_have_text("Hauler")
            p.keyboard.down("Shift")
            cell(2, 0)
            cell(0, 0)
            p.keyboard.up("Shift")
            expect(loc(".batch h2")).to_contain_text("3 selected")
            loc(".batch select").select_option("balance")
            click("Install on selection")
            expect(loc(".batchReport")).to_contain_text("Installed on 2")
            expect(loc(".batchReport")).to_contain_text("Incompatible")
            expect(loc("[data-item=chip] b")).to_have_text("6")
            shot("selection")
            click("Card shortcuts")
            loc('select[aria-label="Shortcut key"]').select_option("3")
            loc('select[aria-label="Shortcut card"]').select_option("logger")
            loc("dialog").get_by_role("button", name="Close", exact=True).click()
            p.keyboard.press("Shift+3")
            expect(loc("[data-item=chip] b")).to_have_text("2")
            p.keyboard.press("Shift+3")
            expect(loc(".batchReport")).to_contain_text("2 × Already installed")
            expect(loc("[data-item=chip] b")).to_have_text("2")
            p.reload()
            expect(loc(".time")).to_have_text("Tick 3", timeout=45000)
            cell(2, 0)
            expect(loc(".inspector h2")).to_have_text("Forester")
            p.keyboard.press("Shift+3")
            expect(loc(".toast")).to_contain_text("Already installed")
            p.keyboard.press("Escape")
            record("PASS mixed selection, compatible installs, saved shortcut and no double debit")
            click("Settings")
            click("中文")
            click("关闭")
            expect(loc(".mission h2")).to_have_text("自由探索浮岛")
            expect(loc('[data-tool="tower"] .toolTip')).to_contain_text("攻击 5 格内的敌人")
            expect(loc('[data-tool="wall"] .toolTip')).to_contain_text("拦截敌方火力")
            click("决策卡")
            click("模型制卡")
            assert "仅返回一个 JSON 对象" in loc(".workshop textarea").first.input_value()
            click("关闭")
            p.set_viewport_size({"width": 390, "height": 844})
            shot("mobile")
            click("设置")
            click("English")
            click("Close")
            record("PASS 7 skips and live language switch")
            p.set_viewport_size({"width": 1440, "height": 900})
            p.wait_for_timeout(320)
            exercise(p, out, 3)
        browser.close()
        assert requests <= {urlsplit(url).hostname, None}, requests
        assert not errors, errors
        print("PASS no uncaught or console errors, no third-party network requests", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", required=True)
    parser.add_argument("--out", type=Path, default=Path("out/browser"))
    parser.add_argument("--quick", action="store_true")
    parser.add_argument("--headed", action="store_true")
    args = parser.parse_args()
    run(args.url, args.out, not args.quick, not args.headed)
