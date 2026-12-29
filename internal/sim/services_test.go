package sim

import (
	"encoding/json"
	"fmt"
	"reflect"
	"strings"
	"testing"
)

const receiveCard = `{"Format":"card-2","Name":"Receive","Desc":"Quote available room","Params":[],"Entries":[
 {"Port":2,"Access":"team","Offer":"receive","Inputs":["want"],"Steps":[
  {"Op":"min","As":"can","Args":["@free","want"]},
  {"Op":"return","Args":["can"]}]}]}`

const deliveryCard = `{"Format":"card-2","Name":"Deliver a batch","Desc":"Adjacent handoff","Params":[{"Name":"batch","Value":24},{"Name":"keep","Value":2}],"Entries":[
 {"Port":0,"Access":"local","Inputs":[],"Steps":[
  {"Op":"pos","To":"LOCAL","Port":1,"Args":[],"As":"can"},
  {"Op":"ge","Args":["can","$batch"],"As":"ready"},
  {"Op":"if","Args":["ready"],"Then":[
    {"Op":"pos","To":"OWNER","Port":2,"Args":["$batch"],"As":"offer"},
    {"Op":"ge","Args":["offer","$batch"],"As":"fits"},
    {"Op":"if","Args":["fits"],"Then":[
      {"Op":"pos","To":"(0,0,0,0,0)","Port":3,"Args":["offer","$batch","$keep"],"As":"ack"},
      {"Op":"return","Args":["ack"]}]}]}]},
 {"Port":1,"Access":"local","Inputs":[],"Steps":[
   {"Op":"sub","Args":["@balance","@fee"],"As":"cash"},
   {"Op":"sub","Args":["cash","$keep"],"As":"cash"},
   {"Op":"max","Args":["cash","0"],"As":"cash"},
   {"Op":"min","Args":["cash","@cargo"],"As":"load"},
   {"Op":"return","Args":["load"]}]}]}`

func equipService(t *testing.T, w *World, id, payload string) string {
	t.Helper()
	u := w.Units[id]
	reg := w.Command(u.Owner, Command{Op: "import", Actor: id, Payload: payload}, false)
	if !reg.OK || reg.Card == "" || reg.Token != 0 {
		t.Fatal("registration", reg)
	}
	r := w.load(one(u.Owner, Command{Op: "load", Actor: id, Cards: []string{reg.Card}}))
	if !r.OK || r.Chip != w.Config.LoadFee {
		t.Fatal("load", r)
	}
	return reg.Card
}

func deliveryFixture(t *testing.T) (*World, *Entity, *Entity, string) {
	t.Helper()
	w := fixture(t, "tutorial")
	u, h := w.Units["u1"], w.Core(0)
	h.Bag[Money] = 965
	u.Bag[Money], u.Cargo = 27, 24
	equipService(t, w, h.ID, receiveCard)
	id := equipService(t, w, u.ID, deliveryCard)
	if r := w.Command("p1", Command{Op: "configure", Actor: u.ID, Mode: "MAIN", Target: h.ID}, false); !r.OK {
		t.Fatal(r)
	}
	return w, u, h, id
}

func TestServiceDelivery(t *testing.T) {
	w, u, h, _ := deliveryFixture(t)
	p := w.Players["p1"]
	w.Step()
	if h.Bag[Money] != 989 || u.Bag[Money] != 2 || u.Cargo != 0 || p.Token != 10 || p.Chip != 2 || u.Trips != 1 {
		t.Fatal(h, u, p)
	}
	w.Step()
	if h.Bag[Money] != 989 || u.Trips != 1 || p.Token != 10 || p.Chip != 2 {
		t.Fatal("charged twice", h, u, p)
	}
	if err := w.Clone().Validate(); err != nil {
		t.Fatal(err)
	}
}

func TestServiceBatchParameter(t *testing.T) {
	w, u, h, id := deliveryFixture(t)
	if r := w.Command("p1", Command{Op: "parameters", Actor: u.ID, Card: id, Goods: Stock{"batch": 26}}, false); !r.OK {
		t.Fatal(r)
	}
	w.Step()
	if u.Bag[Money] != 27 || h.Bag[Money] != 965 || u.Cargo != 24 || w.Players["p1"].Chip != 2 {
		t.Fatal(u, h)
	}
}

func TestServiceCannotForgeAuthority(t *testing.T) {
	w := fixture(t, "tutorial")
	p := w.Players["p1"]
	before := *p
	bad := []string{
		strings.Replace(deliveryCard, "pos", "core", 1),
		strings.Replace(deliveryCard, `"Op":"min"`, `"Op":"min","Op":"max"`, 1),
		strings.Replace(deliveryCard, `"Port":1`, `"port":1`, 1),
		strings.Replace(deliveryCard, `"To":"OWNER"`, `"To":"OWNER","Actor":"h1"`, 1),
		strings.Replace(deliveryCard, `"Port":0`, `"Port":null`, 1),
		strings.Replace(deliveryCard, `"Port":3`, `"Port":77`, 1),
		strings.Replace(deliveryCard, "@cargo", "@otherBalance", 1),
		strings.Replace(deliveryCard, "$keep", "$fake", 1),
		strings.Replace(deliveryCard, "@cargo", "missing", 1),
	}
	for j, raw := range bad {
		for _, c := range []Command{{Op: "generate", Mode: "player"}, {Op: "import"}, {Op: "compose"}} {
			c.Actor, c.Payload = "u1", raw
			if r := w.Command("p1", c, false); r.OK || *p != before || len(w.Cards) != len(Presets()) {
				t.Fatal(j, c.Op, r)
			}
		}
	}
}

func TestServiceReplay(t *testing.T) {
	w, _, _, _ := deliveryFixture(t)
	w.Step()
	saved := w.Clone()
	for range 5 {
		_ = w.View(Viewer{Player: "p1"})
	}
	snapshot := func(v *World) []byte {
		b, err := json.Marshal(v)
		if err != nil {
			t.Fatal(err)
		}
		return b
	}
	if !reflect.DeepEqual(snapshot(saved), snapshot(w)) {
		t.Fatal("view triggered work")
	}
	w.Advance(60, false)
	saved.Advance(60, true)
	if !reflect.DeepEqual(snapshot(saved), snapshot(w)) {
		t.Fatal("replay diverged")
	}
}

func actorConfig(t *testing.T, w *World, u *Entity, mode, target string) {
	t.Helper()
	if r := w.Command(u.Owner, Command{Op: "configure", Actor: u.ID, Mode: mode, Target: target}, false); !r.OK {
		t.Fatal(r)
	}
}

func TestServiceCompetingBatches(t *testing.T) {
	w, u, h, id := deliveryFixture(t)
	p := w.Players["p1"]
	built := w.produce(one("p1", Command{Actor: h.ID, Kind: "courier", At: h.At.Add(Pos{-1, 0}), Cards: []string{id}}))
	if !built.OK {
		t.Fatal(built)
	}
	v := w.Units[built.ID]
	actorConfig(t, w, v, "MAIN", h.ID)
	ids := []string{v.ID, u.ID}
	w.Tick++
	w.sortActors(ids)
	w.Tick--
	first, second := w.Units[ids[0]], w.Units[ids[1]]
	first.Cargo, first.Bag[Money] = 12, 15
	second.Cargo, second.Bag[Money] = 24, 27
	h.Bag[Money] = 965
	if r := w.Command(p.ID, Command{Op: "parameters", Actor: first.ID, Card: id, Goods: Stock{"batch": 12}}, false); !r.OK {
		t.Fatal(r)
	}
	if w.Cards[id].Flow.Params[0].Value != 24 || len(second.Services.Params[id]) != 0 {
		t.Fatal("changed the shared definition")
	}
	before := *p
	w.Step()
	if first.Bag[Money] != 2 || first.Cargo != 0 || second.Bag[Money] != 27 || second.Cargo != 24 || h.Bag[Money] != 977 || *p != before {
		t.Fatal(first, second, h)
	}
	for _, e := range []*Entity{first, second} {
		s := e.Services
		if s.Run.Status != "accepted" || len(s.Run.Settled) != 1 || s.Last == nil || s.Last.OK != (e == first) || s.Last.Fee != map[bool]int{false: 0, true: 1}[e == first] {
			t.Fatal(e.ID, s.Run, s.Last)
		}
	}
}

func TestServiceOverrideAndDisconnect(t *testing.T) {
	w, u, _, id := deliveryFixture(t)
	module := `{"Format":"card-2","Name":"Keep cargo","Desc":"Replace the helper","Params":[],"Entries":[{"Port":1,"Access":"local","Inputs":[],"Steps":[{"Op":"return","Args":["0"]}]}]}`
	r := w.Command("p1", Command{Op: "compose", Actor: u.ID, Payload: module}, false)
	if !r.OK {
		t.Fatal(r)
	}
	p := w.Players["p1"]
	before := *p
	cmd := Command{Actor: u.ID, Op: "load", Cards: []string{r.Card}}
	if fail := w.load(one("p1", cmd)); fail.OK || *p != before || u.Services.Ports[1] != id {
		t.Fatal("implicit override", fail)
	}
	cmd.Mode = "replace"
	if got := w.load(one("p1", cmd)); !got.OK || u.Services.Ports[1] != r.Card || u.Services.Ports[0] != id {
		t.Fatal(got)
	}
	// Reordering the visible collection is not a rewire.
	u.Cards[0], u.Cards[3] = u.Cards[3], u.Cards[0]
	w.Step()
	if u.Cargo != 24 || u.Services.Run.Status != "none" {
		t.Fatal(u.Services.Run)
	}
	if r := w.unload(one("p1", Command{Actor: u.ID, Card: r.Card})); !r.OK {
		t.Fatal(r)
	}
	w.Step()
	if u.Services.Ports[1] != "" || u.Services.Run.Steps[0].Status != "unavailable" || u.Cargo != 24 {
		t.Fatal("silent fallback", u.Services)
	}
	if err := w.Clone().Validate(); err != nil {
		t.Fatal(err)
	}
}

func TestServicePermissionAndConservation(t *testing.T) {
	for _, tc := range []struct{ name, receiver, delivery string }{
		{"plain reply", strings.Replace(receiveCard, `"Offer":"receive",`, "", 1), deliveryCard},
		{"wrong offer", strings.Replace(receiveCard, `"receive"`, `"fund"`, 1), deliveryCard},
		{"not a grant", receiveCard, strings.Replace(deliveryCard, `"offer","$batch","$keep"`, `"24","$batch","$keep"`, 1)},
		{"private", strings.Replace(receiveCard, `"team","Offer":"receive"`, `"local"`, 1), deliveryCard},
		{"cannot withdraw against deposit", receiveCard, strings.Replace(deliveryCard, `"Port":3,"Args":["offer","$batch","$keep"]`, `"Port":7,"Args":["offer","$batch"]`, 1)},
	} {
		t.Run(tc.name, func(t *testing.T) {
			w := fixture(t, "tutorial")
			u, h := w.Units["u1"], w.Core(0)
			u.Bag[Money], u.Cargo = 27, 24
			equipService(t, w, u.ID, tc.delivery)
			equipService(t, w, h.ID, tc.receiver)
			actorConfig(t, w, u, "MAIN", h.ID)
			w.Step()
			if u.Bag[Money] != 27 || h.Bag[Money] != 31 || u.Services.Last != nil || len(u.Services.Run.Settled) != 0 {
				t.Fatal(u.Services.Run)
			}
		})
	}
}

func TestServicePreviewAndSourceCharges(t *testing.T) {
	for _, source := range []string{"compose", "generate", "import"} {
		t.Run(source, func(t *testing.T) {
			w := fixture(t, "tutorial")
			u, h, p := w.Units["u1"], w.Core(0), w.Players["p1"]
			u.Bag[Money], u.Cargo = 27, 24
			equipService(t, w, h.ID, receiveCard)
			fixed := strings.Replace(deliveryCard, "OWNER", fmt.Sprintf("T3@%d,%d", h.At.X, h.At.Y), 1)
			snapshot, _ := json.Marshal(w)
			cmd := Command{Op: "previewFlow", Actor: u.ID, Payload: fixed}
			r := w.Command("p1", cmd, false)
			now, _ := json.Marshal(w)
			if !r.OK || r.Preview == nil || len(r.Preview.Settled) != 1 || !r.Preview.Settled[0].OK || string(snapshot) != string(now) {
				t.Fatal("preview changed the world", r)
			}
			cmd.Op = source
			fee, imports := 0, 1
			if source == "generate" {
				cmd.Mode = "player"
				fee = 3
			}
			if source == "import" {
				imports++
			}
			r = w.Command("p1", cmd, false)
			if !r.OK || p.Token != 10-fee || p.Chip != 4 || p.Imported != imports || w.DSLVersion != "card-2" {
				t.Fatal(r, p)
			}
			if got := w.Command("p1", Command{Op: "load", Actor: u.ID, Cards: []string{r.Card}, Request: "loadcard"}, false); !got.Queued {
				t.Fatal(got)
			}
			w.Step()
			if !w.Results["loadcard"].OK || u.Services.Run != nil || p.Chip != 2 {
				t.Fatal(u.Services, p)
			}
			w.Step()
			if !u.Services.Last.OK || p.Chip != 2 || h.Bag[Money] != 55 {
				t.Fatal(u.Services, p, h)
			}
		})
	}
}

func TestServiceIndependentRequestAfterFault(t *testing.T) {
	w := fixture(t, "tutorial")
	u, h := w.Units["u1"], w.Core(0)
	u.Bag[Money], u.Cargo = 27, 24
	badAfter := strings.Replace(deliveryCard, `{"Op":"return","Args":["ack"]}`, `{"Op":"add","Args":["1000000","1"],"As":"oops"}`, 1)
	equipService(t, w, h.ID, receiveCard)
	equipService(t, w, u.ID, badAfter)
	actorConfig(t, w, u, "MAIN", h.ID)
	w.Step()
	if u.Services.Run.Fault != "overflow" || u.Services.Run.Status != "fault" || !u.Services.Last.OK || h.Bag[Money] != 55 || u.Bag[Money] != 2 {
		t.Fatal(u.Services.Run)
	}
	w.Step()
	if u.Services.Run.Fault != "" || u.Services.Run.Status != "none" || u.Trips != 1 {
		t.Fatal("the frame did not restart")
	}
}

func tinyFlow(body string) string {
	return `{"Format":"card-2","Name":"Test","Desc":"Test case","Params":[],"Entries":[{"Port":0,"Access":"local","Inputs":[],"Steps":[` + body + `]}]}`
}

func TestServiceIntermediaryAndCompensation(t *testing.T) {
	// One real T3 action, then a different rejected request. The provider
	// independently decides what to do next time it is invited to run.
	for _, tc := range []struct {
		mode              string
		initial, finalFee int
		policy            string
	}{
		{"keep", 20, 1, "hold"}, {"compensate", 20, 2, "resume"}, {"insufficient", 1, 1, "hold"},
	} {
		t.Run(tc.mode, func(t *testing.T) {
			w, err := New("trial", Spec{Mode: "lab", Scenario: "beacon", Players: 1})
			if err != nil {
				t.Fatal(err)
			}
			h, b := w.Core(0), w.Units["signal1"]
			h.Bag[Money] = tc.initial
			advice := `{"Format":"card-2","Name":"Coordinator","Desc":"Can undo hold","Params":[],"Entries":[
    {"Port":2,"Access":"team","Inputs":["x","y","signal"],"Steps":[
     {"Op":"known","Args":["@last"],"As":"previous"},
     {"Op":"if","Args":["previous"],"Then":[
        {"Op":"pos","To":"(0,0,0,0,0)","Port":4,"Args":["x","y","2"],"As":"undo"},
        {"Op":"return","Args":["undo"]}]},
     {"Op":"pos","To":"(0,0,0,0,0)","Port":4,"Args":["x","y","signal"],"As":"hold"},
     {"Op":"pos","To":"(0,0,0,0,0)","Port":4,"Args":["x","y","2"],"As":"again"},
     {"Op":"return","Args":["again"]}]}]}`
			if tc.mode == "keep" {
				advice = strings.Replace(advice, `{"Op":"pos","To":"(0,0,0,0,0)","Port":4,"Args":["x","y","2"],"As":"undo"}`, `{"Op":"set","Args":["0"],"As":"undo"}`, 1)
			}
			equipService(t, w, h.ID, advice)
			equipService(t, w, b.ID, tinyFlow(`{"Op":"pos","To":"OWNER","Port":2,"Args":["@x","@y","1"],"As":"answer"},{"Op":"return","Args":["answer"]}`))
			actorConfig(t, w, b, "MAIN", h.ID)
			w.Step()
			if b.Services.Run.Status != "denied" || w.policy(b.At) != "hold" || h.Bag[Money] != tc.initial-1 || b.Bag[Money] != 10 || h.Services.Run != nil || !h.Services.Last.OK {
				t.Fatal("first request", h, b.Services.Run)
			}
			actorConfig(t, w, b, "STATIC", h.ID)
			w.Advance(5, true)
			if h.Bag[Money] != tc.initial-1 || w.policy(b.At) != "hold" {
				t.Fatal("STATIC repeated a side effect")
			}
			actorConfig(t, w, b, "MAIN", h.ID)
			w.Step()
			if h.Bag[Money] != tc.initial-tc.finalFee || w.policy(b.At) != tc.policy || b.Bag[Money] != 10 || h.Services.Last.OK != (tc.mode != "insufficient") {
				t.Fatal(h, b.Services.Run)
			}
			if err := w.Clone().Validate(); err != nil {
				t.Fatal(err)
			}
		})
	}
}

func TestServiceLocalityAndSafety(t *testing.T) {
	tests := []struct {
		name, steps, status, fault string
		value                      int
	}{
		{"none", `{"Op":"return","Args":[]}`, "none", "", 0},
		{"refused", `{"Op":"reject","Args":[]}`, "denied", "", 0},
		{"unknown", `{"Op":"if","Args":["@available"],"Then":[{"Op":"return","Args":["4"]}],"Else":[{"Op":"return","Args":["3"]}],"Unknown":[{"Op":"return","Args":["2"]}]}`, "number", "", 2},
		{"cycle", `{"Op":"pos","To":"LOCAL","Port":0,"Args":[]}`, "fault", "cycle", 0},
		{"unknown owner", `{"Op":"pos","To":"OWNER","Port":1,"As":"r","Args":[]},{"Op":"return","Args":["r"]}`, "unavailable", "", 0},
		{"branch skips call", `{"Op":"if","Args":["0"],"Then":[{"Op":"pos","To":"LOCAL","Port":0,"Args":[]}]},{"Op":"return","Args":["5"]}`, "number", "", 5},
	}
	for _, tc := range tests {
		t.Run(tc.name, func(t *testing.T) {
			w := fixture(t, "tutorial")
			u := w.Units["u1"]
			equipService(t, w, u.ID, tinyFlow(tc.steps))
			w.Step()
			if r := u.Services.Run; r.Status != tc.status || r.Value != tc.value || r.Fault != tc.fault || u.Bag[Money] != 8 || len(r.Settled) != 0 {
				t.Fatal(r)
			}
		})
	}
}

func TestServiceAddressAndPrivateProjection(t *testing.T) {
	w := fixture(t, "network")
	a, h := w.Core(0), w.Core(1)
	equipService(t, w, h.ID, receiveCard)
	if r := w.Command("p1", Command{Actor: a.ID, Op: "import", Payload: receiveCard}, false); !r.OK {
		t.Fatal(r)
	}
	foreign := fmt.Sprintf(`{"Op":"pos","To":"T3@%d,%d","Port":2,"Args":["1"],"As":"q"},{"Op":"return","Args":["q"]}`, h.At.X, h.At.Y)
	equipService(t, w, a.ID, tinyFlow(foreign))
	if r := w.Command("p1", Command{Op: "configure", Actor: a.ID, Target: h.ID, Mode: "MAIN"}, false); r.OK {
		t.Fatal("accepted another seat")
	}
	w.Step()
	if a.Services.Run.Status != "unavailable" || a.Services.Run.Steps[0].Provider != "" {
		t.Fatal("foreign disclosure", a.Services.Run)
	}
	for _, v := range []Viewer{{Player: "p2"}, {Player: "p2", Debug: true, Intel: true, Vision: true}} {
		view := w.View(v)
		if view.Units[a.ID].Services != nil || len(view.Units[a.ID].FlowFields) > 0 {
			t.Fatal("private service disclosure")
		}
		for _, c := range view.Cards {
			if c.Owner == "p1" {
				t.Fatal("foreign code disclosed")
			}
		}
	}
}

func TestServiceHiddenTickAndPersistence(t *testing.T) {
	w := fixture(t, "tutorial")
	if w.DSLVersion != "card-1" || w.Clone().Validate() != nil {
		t.Fatal("legacy world")
	}
	u := w.Units["u1"]
	raw := tinyFlow(`{"Op":"return","Args":["@tick"]}`)
	id := equipService(t, w, u.ID, raw)
	w.Step()
	if u.Services.Run.Value != 1 {
		t.Fatal(u.Services.Run)
	}
	w.ClockHidden = true
	w.Step()
	if u.Services.Run.Status != "unknown" || w.View(Viewer{Player: "p1"}).Units[u.ID].Services.Run != nil {
		t.Fatal("revoked clock")
	}
	if w.Command("p1", Command{Op: "import", Actor: u.ID, Payload: raw}, false).OK {
		t.Fatal("registered hidden tick")
	}
	if err := w.Clone().Validate(); err != nil {
		t.Fatal(err)
	}
	for _, breakSave := range []func(*World){
		func(v *World) { v.DSLVersion = DSLVersion },
		func(v *World) { v.Units[u.ID].Services.Ports[1] = id },
		func(v *World) { v.Units[u.ID].Services.Mode = "OTHER" },
		func(v *World) { v.Cards[id].Flow.Entries[0].Steps[0].Op = "core" },
		func(v *World) { v.Units[u.ID].Services = nil },
	} {
		v := w.Clone()
		breakSave(v)
		if v.Validate() == nil {
			t.Fatal("loaded inconsistent service")
		}
	}
}

func TestServiceModesAndGuards(t *testing.T) {
	w, u, h, _ := deliveryFixture(t)
	actorConfig(t, w, u, "STATIC", h.ID)
	w.Step()
	if u.Services.Run != nil || u.Cargo != 24 {
		t.Fatal("unexpected automatic run")
	}
	actorConfig(t, w, u, "MAIN", h.ID)
	w.Pending = []Intent{one("p1", Command{Actor: u.ID, Op: "collect", Amount: 1, At: u.At})}
	w.Step()
	if u.Services.Run != nil || u.Cargo != 24 {
		t.Fatal("manual command lost priority")
	}
	w.Units["world"].Disabled = true
	w.Step()
	if u.Services.Run.Status != "unavailable" || u.Cargo != 24 {
		t.Fatal("bypassed disabled T4")
	}
	w.Units["world"].Disabled = false
	var intents []Intent
	w.runServices([]string{u.ID}, map[string]bool{}, &intents)
	if len(intents) != 1 {
		t.Fatal(u.Services.Run)
	}
	h.Disabled = true
	w.resolve(intents)
	if u.Services.Last.OK || u.Cargo != 24 || u.Bag[Money] != 27 || h.Bag[Money] != 965 {
		t.Fatal("stale target")
	}
}

func TestServiceSettingsNeverReuseTrace(t *testing.T) {
	w, u, h, id := deliveryFixture(t)
	w.Step()
	receipt := u.Services.Last
	if receipt == nil || !receipt.OK {
		t.Fatal(receipt)
	}
	if r := w.Command("p1", Command{Op: "parameters", Actor: u.ID, Card: id, Goods: Stock{"batch": 26}}, false); !r.OK || u.Services.Run != nil || u.Services.Last != receipt {
		t.Fatal("wrong execution highlighted after changing effective values", r)
	}
	w.Step()
	actorConfig(t, w, u, "STATIC", h.ID)
	if u.Services.Run != nil || u.Services.Last != receipt {
		t.Fatal("stale MAIN trace or lost settlement")
	}
}

func TestServiceRegistrationPreservesUnrelatedPresetCache(t *testing.T) {
	w := fixture(t, "tutorial")
	cmd := Command{Op: "generate", Actor: "u1", Mode: "mock", Goal: "带回 30"}
	first := w.Command("p1", cmd, false)
	if !first.OK || first.Cached {
		t.Fatal(first)
	}
	equipService(t, w, w.Core(0).ID, receiveCard)
	second := w.Command("p1", cmd, false)
	if !second.OK || !second.Cached || first.Card != second.Card || w.Players["p1"].Generated != 1 {
		t.Fatal("unrelated registration charged for the same old rule", second)
	}
}

func TestServiceCollectionChecksEquippedCapability(t *testing.T) {
	for _, n := range []int{24, 51} {
		w := fixture(t, "tutorial")
		u := w.Units["u1"]
		u.At = u.Source
		w.cell(u.Source).Values[Money] = 100
		equipService(t, w, u.ID, tinyFlow(fmt.Sprintf(`{"Op":"pos","To":"(0,0,0,0,0)","Port":6,"Args":["%d"],"As":"q"},{"Op":"return","Args":["q"]}`, n)))
		w.Step()
		if n == 24 {
			if u.Cargo != 24 || !u.Services.Last.OK {
				t.Fatal(u.Services.Run)
			}
		} else if u.Services.Run.Status != "denied" || u.Cargo != 0 || u.Bag[Money] != 8 || u.Services.Last != nil {
			t.Fatal("service ignored per-collection limit", u.Services.Run)
		}
	}
}

func TestServiceMovingOwnerAndFixedAddress(t *testing.T) {
	w := fixture(t, "tutorial")
	u, h := w.Units["u1"], w.Core(0)
	equipService(t, w, u.ID, `{"Format":"card-2","Name":"Locator","Desc":"Supply own X","Params":[],"Entries":[{"Port":2,"Access":"team","Inputs":[],"Steps":[{"Op":"return","Args":["@x"]}]}]}`)
	equipService(t, w, h.ID, tinyFlow(fmt.Sprintf(`{"Op":"pos","To":"T2@%d,%d","Port":2,"Args":[],"As":"there"},{"Op":"pos","To":"OWNER","Port":2,"Args":[],"As":"mobile"},{"Op":"return","Args":["mobile"]}`, u.At.X, u.At.Y)))
	actorConfig(t, w, h, "MAIN", u.ID)
	w.Step()
	if h.Services.Run.Value != u.At.X || h.Services.Run.Steps[0].Value != u.At.X {
		t.Fatal(h.Services.Run)
	}
	u.At = u.Source
	w.Step()
	r := h.Services.Run
	if r.Status != "number" || r.Value != u.At.X || r.Steps[0].Status != "unavailable" || r.Steps[1].Provider != u.ID {
		t.Fatal("OWNER failed to follow the entity or fixed position moved", r)
	}
}

func TestServiceAcyclicWorkBound(t *testing.T) {
	for _, burst := range []int{1, 8} {
		w := fixture(t, "tutorial")
		call := `{"Op":"pos","To":"LOCAL","Port":1,"Args":[]}`
		body := strings.TrimSuffix(strings.Repeat(call+",", 28), ",")
		leaf := strings.Repeat(`{"Op":"set","Args":["1"],"As":"n"},`, burst-1) + `{"Op":"return","Args":["1"]}`
		draft := strings.TrimSuffix(tinyFlow(body), "]}") + `,{"Port":1,"Access":"local","Inputs":[],"Steps":[` + leaf + `]}]}`
		u := w.Units["u1"]
		equipService(t, w, u.ID, draft)
		w.Step()
		if r := u.Services.Run; r.Status != "fault" || r.Fault != "limit" || len(r.Steps) > maxRunSteps || len(r.Settled) != 0 || burst == 8 && len(r.Steps) != maxRunSteps {
			t.Fatal("unbounded invocation or wrong fault", r)
		}
	}
}

func TestServiceCompetingFunding(t *testing.T) {
	w := fixture(t, "tutorial")
	u, h := w.Units["u1"], w.Core(0)
	h.Bag[Money] = 100
	grant := strings.NewReplacer(`"receive"`, `"fund"`, `"@free"`, `"@balance"`).Replace(receiveCard)
	equipService(t, w, h.ID, grant)
	raw := tinyFlow(`{"Op":"pos","To":"OWNER","Port":2,"Args":["7"],"As":"grant"},{"Op":"pos","To":"(0,0,0,0,0)","Port":7,"Args":["grant","7"],"As":"ack"},{"Op":"return","Args":["ack"]}`)
	id := equipService(t, w, u.ID, raw)
	built := w.produce(one("p1", Command{Actor: h.ID, Kind: "courier", At: h.At.Add(Pos{-1, 0}), Cards: []string{id}}))
	if !built.OK {
		t.Fatal(built)
	}
	v := w.Units[built.ID]
	actorConfig(t, w, u, "MAIN", h.ID)
	actorConfig(t, w, v, "MAIN", h.ID)
	h.Bag[Money] = 15
	w.Step()
	// Both saw the same seven spendable credits. No single grant permits
	// reducing the base's balance below eight.
	if u.Services.Run.Status != "accepted" || v.Services.Run.Status != "accepted" || u.Services.Last.OK == v.Services.Last.OK || u.Bag[Money]+v.Bag[Money] != 22 || h.Bag[Money] != 8 || u.Services.Last.Fee+v.Services.Last.Fee != 1 {
		t.Fatal("competing draw exceeded the grant", u.Services.Last, v.Services.Last, h.Bag)
	}
}

func TestServiceScopedNavigation(t *testing.T) {
	w := fixture(t, "tutorial")
	u, h := w.Units["u1"], w.Core(0)
	destination := h.At.Add(Pos{1, 1})
	equipService(t, w, u.ID, tinyFlow(fmt.Sprintf(`{"Op":"pos","To":"(0,0,0,0,0)","Port":5,"Args":["%d","%d","0"],"As":"move"},{"Op":"return","Args":["move"]}`, destination.X, destination.Y)))
	w.Step()
	if u.Services.Run.Status != "denied" || u.Bag[Money] != 8 || u.At == destination {
		t.Fatal("linked routing used outside a trip", u.Services.Run)
	}
	if r := w.load(one("p1", Command{Actor: u.ID, Cards: []string{"route"}})); !r.OK {
		t.Fatal(r)
	}
	w.Step()
	if u.At != destination || u.Bag[Money] != 7 || !u.Services.Last.OK {
		t.Fatal("independent route not honored", u.Services.Run)
	}
}
