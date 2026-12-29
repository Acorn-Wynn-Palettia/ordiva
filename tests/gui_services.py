"""Exercise real card-2 UI, engine, receipts and reload in throwaway profiles."""
import json
import re
from urllib.parse import urlsplit

from gui_provider import GOAL, KEY, MODEL, PASSWORD, assert_private, provider
from gui_support import Client, expect, host, suite, OUTPUT


def compose(c, actor, template):
    c.field("装载对象").select_option(actor)
    c.click("编排服务卡")
    c.field("从模板或原卡开始").select_option(str(template))


def register(c):
    result = c.action("校验并登记")
    assert result["Card"] and not any(result.get(k) for k in ("Chip", "Token", "Cost"))
    return result["Card"]


def load(c):
    result = c.action(re.compile("^装载服务卡"))
    assert result["Chip"] == 2 and not result.get("Token")


def haul(c):
    # Fixed addresses are world coordinates. Use the same seed for the import.
    c.create("单房教程")
    c.click("策略")
    compose(c, "h1", 1)
    expect(c.dialog).to_contain_text("请先备份存档")
    recv = register(c)
    load(c)
    expect(c.dialog.locator(".service-settings")).to_contain_text("STATIC")
    compose(c, "u1", 1)
    expect(c.dialog).not_to_contain_text("请先备份存档")
    c.field("卡名").fill("短途往返检查")
    c.field("默认值 $batch").fill("24")
    preview = c.action("隔离试跑一步")["Preview"]
    assert preview["Status"] == "accepted" and preview["Settled"][0]["Action"] == "move"
    assert preview["Tick"] == 2
    expect(c.page.locator(".tick b")).to_have_text("0001")
    courier = register(c)
    load(c)
    expect(c.dialog.locator(".service-settings")).to_contain_text("MAIN")
    with c.page.expect_download() as dl:
        c.click("导出原卡")
    exported = dl.value.path().read_text()
    draft = json.loads(exported)
    assert len(exported.encode()) <= 8192 and draft["Format"] == "card-2"
    assert [e["Port"] for e in draft["Entries"]] == [0, 1]
    c.close_dialog()
    c.step_to(7)
    g = c.report("services-delivery")["Game"]
    unit = g["Units"]["u1"]
    run = unit["Services"]["Run"]
    assert unit["Bag"]["credit"] == 2 and unit["Cargo"] == 0 and unit["Trips"] == 1
    assert run["Status"] == "accepted" and len(run["Settled"]) == 1
    settled = run["Settled"][0]
    assert settled["OK"] and settled["Amount"] == 24 and settled["Fee"] == 1
    assert [s["Provider"] for s in run["Steps"] if s["Op"] == "pos"] == ["u1","h1","world"]
    assert g["Units"]["h1"]["Services"]["Ports"] == {"2": recv, "7": recv}
    assert g["Me"]["Chip"] == 2 and g["Me"]["Token"] == 10
    assert g["Cards"][courier]["Flow"]["Entries"] == draft["Entries"]
    c.click("策略")
    c.field("装载对象").select_option("u1")
    c.dialog.locator(".flow-trace summary").click()
    expect(c.dialog.locator(".flow-trace")).to_contain_text("结算成功")
    c.photo("services-trace")
    c.click(re.compile("^短途往返检查"))
    assert c.dialog.locator(".flow-statement.visited").count() > 5
    c.field("$batch").fill("26")
    c.action("应用参数")
    c.close_dialog()
    c.page.reload()
    c.startup()
    c.step_to(14)
    g = c.report("services-tune")["Game"]
    unit = g["Units"]["u1"]
    assert unit["Trips"] == 2 and unit["Services"]["Last"]["Amount"] == 26
    assert unit["Services"]["Params"][courier]["batch"] == 26
    assert g["Cards"][courier]["Flow"]["Params"][0]["Value"] == 24
    assert g["Me"]["Chip"] == 2 and g["Me"]["Token"] == 10
    c.click("策略")
    c.field("装载对象").select_option("u1")
    c.click(re.compile("^短途往返检查"))
    c.action("恢复卡片默认值")
    expect(c.field("$batch")).to_have_value("24")
    c.dialog.locator(".service-settings summary").filter(has_text="OWNER").click()
    c.field("运行模式").select_option("STATIC")
    c.field("所属实体 · OWNER").select_option("h1")
    c.action("应用运行设置")
    c.close_dialog()
    c.step_to(16)
    g = c.report("services-static")["Game"]
    u = g["Units"]["u1"]
    assert u["Services"]["Mode"] == "STATIC" and u["Services"]["OwnerID"] == "h1"
    assert u["Trips"] == 2 and u["Bag"]["credit"] == 2
    c.click("策略")
    c.field("装载对象").select_option("u1")
    c.dialog.locator(".service-settings summary").filter(has_text="OWNER").click()
    c.field("运行模式").select_option("MAIN")
    c.action("应用运行设置")
    c.close_dialog()
    c.advance(14)
    g = c.report("services-repeat")["Game"]
    u = g["Units"]["u1"]
    assert u["Trips"] == 4 and u["Services"]["Last"]["Amount"] == 24
    # The t30 quota grant is independent of the two installations.
    assert g["Me"]["ChipSpent"] == 8 and g["Me"]["TokenSpent"] == 0
    assert g["Me"]["Chip"] == 2 + g["Config"]["ChipGrant"]
    assert g["Me"]["Token"] == 10 + g["Config"]["TokenGrant"]
    c.click("策略")
    compose(c, "u1", 2)
    helper = register(c)
    expect(c.dialog).to_contain_text("将替换端口")
    c.click(re.compile("^装载服务卡"))
    c.click("取消", c.page.get_by_role("alertdialog"))
    c.click(re.compile("^装载服务卡"))
    assert c.action("确认", c.page.get_by_role("alertdialog"))["Chip"] == 2
    c.close_dialog()
    after = c.report("services-module")["Game"]["Units"]["u1"]["Services"]
    assert after["Ports"] == {"0": courier, "1": helper}
    c.click("策略")
    c.field("装载对象").select_option("u1")
    c.click(re.compile("^:1 "), c.dialog.locator(".flow-ports").first)
    c.action("已装载 · 卸下")
    c.click(re.compile("^:0 "), c.dialog.locator(".flow-ports").first)
    expect(c.dialog).to_contain_text("当前无法接通")
    expect(c.dialog).to_contain_text("未接入")
    c.close_dialog()
    print("Service cards: preview, delivery, tune, reload, STATIC, MAIN and four deliveries passed")
    return exported


def importing(c, exported):
    c.create("单房教程")
    c.click("策略")
    compose(c, "h1", 1)
    register(c)
    load(c)
    c.field("装载对象").select_option("u1")
    c.click("异地导入")
    c.field("决策卡格式").select_option("card-2")
    prompt = c.field("完整生成提示词").input_value()
    assert all(s in prompt for s in ("card-2", "LOCAL", "OWNER", "receive", "fund", "8192", "@balance",
                                     '"collectLimit":50', '"route":"linked"'))
    assert not any(s in prompt for s in ("p1/", "h1", '"OwnerID"', '"Services"', "spare"))
    invalid = exported.replace('"Op":"ge"', '"Op":"ge","Op":"ge"', 1)
    c.field("决策卡 JSON").fill(invalid)
    c.click("校验并导入")
    expect(c.dialog.get_by_role("alert")).to_be_visible()
    c.field("决策卡 JSON").fill(exported.replace('"@cargo"', '"@private"', 1))
    denied = c.action("校验并导入", ok=False)
    assert not denied.get("Token") and ":0 / 1" in denied["Message"]
    c.field("决策卡 JSON").fill(exported)
    result = c.action("校验并导入")
    assert result["Card"] and not result.get("Token")
    load(c)
    c.close_dialog()
    c.step_to(7)
    g = c.report("services-import")["Game"]
    prior = json.loads((OUTPUT / "services-delivery.json").read_text())["Game"]
    assert g["Units"]["u1"]["Services"]["Run"]["Steps"] == prior["Units"]["u1"]["Services"]["Run"]["Steps"]
    assert g["Units"]["u1"]["Trips"] == 1 and g["Me"]["Token"] == 10 and g["Me"]["Chip"] == 2
    print("Service cards: duplicate and forbidden data rejected, import replayed the exported behavior")


def beacon(c):
    c.create("隔离试验", scenario="beacon", seats=1)
    c.click("策略")
    compose(c, "h1", 2)
    register(c)
    load(c)
    compose(c, "signal1", 0)
    register(c)
    load(c)
    c.close_dialog()
    c.step_to(3)
    g = c.report("services-beacon")["Game"]
    b = g["Units"]["signal1"]
    run = b["Services"]["Run"]
    assert [s["Provider"] for s in run["Steps"] if s["Op"] == "pos"] == ["h1", "world"]
    assert run["Status"] == "accepted" and b["Bag"]["credit"] == 9
    assert run["Settled"][0]["Actor"] == "signal1" and run["Settled"][0]["Action"] == "write"
    assert not g["Units"]["h1"]["Services"].get("Run")
    print("Service cards: lab beacon requests advice then pays for its own local write")


def fixture(c, service):
    c.create("单房教程")
    game = urlsplit(c.page.url).netloc
    secrets = [KEY, PASSWORD, GOAL, MODEL, service.base]
    unsafe = []

    def observe(req):
        if urlsplit(req.url).netloc == game:
            if any(s in req.url or s in (req.post_data or "") for s in secrets):
                unsafe.append(req.resource_type)
        elif req.url.startswith(("http:", "https:")) and req.url != service.base+"/v1/chat/completions":
            unsafe.append(req.resource_type)

    c.page.on("request", observe)
    c.click("策略")
    c.field("装载对象").select_option("u1")
    c.click("个人接口")
    c.field("决策卡格式").select_option("card-2")
    c.field("接口地址").fill(service.base + "/v1/")
    c.field("模型名称").fill(MODEL)
    c.field("API 密钥").fill(KEY)
    c.field("本机口令").fill(PASSWORD)
    c.click("加密保存并解锁")
    expect(c.dialog).to_contain_text("个人接口已解锁")
    c.field("策略目标").fill(GOAL)
    c.dialog.locator("summary").filter(has_text="完整生成提示词").click()
    prompt = c.field("完整生成提示词").input_value()
    assert "card-2" in prompt and GOAL in prompt
    entry = dict(Port=0, Access="local", Inputs=[], Steps=[dict(Op="return", Args=["@balance"])])
    card = dict(Format="card-2", Name="Read balance", Desc="Observe once", Params=[], Entries=[entry])
    service.content = json.dumps({**card, "Name": KEY})
    c.click("生成并校验")
    expect(c.dialog.get_by_role("alert")).to_contain_text("未取得有效")
    service.content = json.dumps(card)
    result = c.action("生成并校验")
    assert result["Card"] and result["Token"] == 3 and not result.get("Chip")
    load(c)
    c.close_dialog()
    c.step_to(3)
    g = c.report("services-personal")["Game"]
    u = g["Units"]["u1"]
    assert u["Services"]["Run"]["Value"] == u["Bag"]["credit"] == 8
    assert g["Me"]["Token"] == 7 and g["Me"]["Chip"] == 4 and len(service.calls) == 2
    for path, authorized, private, body in service.calls:
        assert path == "/v1/chat/completions" and authorized and private
        assert body["messages"] == [{"role":"user","content":prompt}]
    assert not unsafe and not any(s in json.dumps(g) for s in secrets)
    assert_private(c, secrets)
    c.external.clear()  # both loopback requests were checked above
    print("Service cards: local CORS fixture, private API settings, one generation fee and one load passed")


def mobile(c):
    c.click("Cards")
    c.field("Load onto").select_option("u1")
    c.click("Compose")
    c.field("Start from a template or card").select_option("1")
    steps = c.dialog.locator(".flow-statement")
    assert steps.count() > 20
    first = steps.first
    first.locator("summary").first.click()
    first.get_by_label("Pick value 2", exact=True).select_option("$fuel")
    expect(first.locator("summary").first).to_contain_text("$fuel")
    first.get_by_label("Pick value 2", exact=True).select_option("$batch")
    c.field("Default $batch").fill("26")
    c.page.locator("dialog .language").click()
    expect(c.field("默认值 $batch")).to_have_value("26")
    c.page.locator("dialog .language").click()
    expect(first.locator("summary").first).to_contain_text("$batch·26")
    expect(c.dialog).to_contain_text("Short haul")
    c.photo("services-mobile")
    assert c.dialog.evaluate("d=>d.scrollWidth<=d.clientWidth+1")
    assert not re.search(r"[\u4e00-\u9fff]", c.dialog.inner_text())
    result = c.action("Try one isolated tick")
    assert result["Preview"]["Status"] == "accepted"
    assert result["Preview"]["Steps"][0]["Args"] == ["0", "26"]
    expect(first).to_have_class(re.compile("visited"))
    expect(c.dialog).to_contain_text("Settled")
    assert not re.search(r"[\u4e00-\u9fff]", c.dialog.inner_text())
    print("Service cards: English narrow editor, preview, translation and layout passed")


if __name__ == "__main__":
    with suite() as (browser, directory), host(directory) as (_, launcher):
        c = Client(browser, launcher.read_text()).startup()
        exported = haul(c)
        importing(c, exported)
        beacon(c)
        with provider() as service:
            fixture(c, service)
        c.create("单房教程")
        c.finish()
        en = Client(browser, launcher.read_text(), mobile=True, locale="en-US").startup()
        mobile(en)
        en.finish()
