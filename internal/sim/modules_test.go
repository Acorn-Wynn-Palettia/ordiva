package sim

import (
	"fmt"
	"reflect"
	"testing"
)

func moduleUnit(t *testing.T, w *World, cards ...string) *Entity {
	t.Helper()
	h := w.Core(0)
	r := w.produce(one("p1", Command{Actor: h.ID, Kind: "worker", At: h.At.Add(Pos{1, 0}), Cards: cards}))
	if !r.OK {
		t.Fatal(r)
	}
	return w.Units[r.ID]
}

func TestObservedDetourSurvivesFogAndReload(t *testing.T) {
	for _, cards := range [][]string{{"route"}, {"route", "sight"}} {
		w, err := New("detour", Spec{Seed: 731, Mode: "lab", Players: 2})
		if err != nil {
			t.Fatal(err)
		}
		u := moduleUnit(t, w, cards...)
		dest := Pos{10, -5}
		if r := w.Command("p1", Command{Op: "assign", Mode: "navigate", Actor: u.ID, At: dest}, false); !r.OK {
			t.Fatal(r)
		}
		for i := 0; i < 12; i++ {
			w.Step()
		}
		reloaded := w.Clone()
		if err := reloaded.Validate(); err != nil {
			t.Fatal(err)
		}
		for _, sim := range []*World{w, reloaded} {
			for i := 0; i < 6 && !sim.Units[u.ID].Hold; i++ {
				sim.Step()
			}
			a := sim.Units[u.ID]
			if a.At != dest || !a.Hold || a.Bag[Money] < 1 {
				t.Fatalf("cards=%v, stopped at %v with %d Credit: %s", cards, a.At, a.Bag[Money], a.Why)
			}
		}
		if !reflect.DeepEqual(w.Units[u.ID], reloaded.Units[u.ID]) {
			t.Fatal("reload changed route")
		}
	}
}

func TestHiddenObstaclesDoNotChangePlansOrBudgets(t *testing.T) {
	w, err := New("budget", Spec{Mode: "lab", Players: 2, Seed: 3})
	if err != nil {
		t.Fatal(err)
	}
	h := w.Core(0)
	u := moduleUnit(t, w, "gather", "return")
	u.At = w.Core(1).Source
	u.Source = u.At
	u.Hold = true
	u.Bag[Money] = len(w.plannedRoute(u, u.At, h.At, 1)) + 2
	other := w.Clone()
	block := h.At.Add(Pos{8, 0})
	other.addTarget(block, false).Owner = "p2"
	viewer := Viewer{Player: "p1"}
	if w.visibleAt("p1", block) || !reflect.DeepEqual(w.View(viewer), other.View(viewer)) {
		t.Fatal("blocker must be hidden")
	}
	for _, world := range []*World{w, other} {
		if r := world.transfer(one("p1", Command{Op: "collect", Actor: u.ID, Amount: 2, Item: Money, At: u.At})); !r.OK {
			t.Error(r)
		}
	}

	w, err = New("beam", Spec{Mode: "lab", Players: 2, Seed: 731})
	if err != nil {
		t.Fatal(err)
	}
	u = moduleUnit(t, w, "route", "sight", "strike")
	h = w.Core(0)
	r := w.produce(one("p1", Command{Actor: h.ID, Kind: "worker", At: h.At.Add(Pos{-1, 0})}))
	if !r.OK {
		t.Fatal(r)
	}
	u.At = Pos{10, 0}
	w.Units[r.ID].At = Pos{20, 0}
	target := w.addTarget(Pos{18, 0}, false)
	other = w.Clone()
	hidden := Pos{16, 0}
	other.cell(hidden).Values[Rock] = 2
	if w.visibleAt("p1", hidden) || !reflect.DeepEqual(w.View(viewer), other.View(viewer)) {
		t.Fatal("rock must be hidden")
	}
	p := w.plannedRoute(u, u.At, target.At, 3)
	q := other.plannedRoute(other.Units[u.ID], u.At, target.At, 3)
	if !reflect.DeepEqual(p, q) {
		t.Fatalf("hidden obstruction changed route %v vs %v", p, q)
	}
}

func TestRouteConditionAndReturnPreview(t *testing.T) {
	w := fixture(t, "tutorial")
	w.Advance(6, false)
	u, h := w.Units["u1"], w.Core(0)
	reg := w.Command("p1", Command{Op: "import", Actor: u.ID, Payload: `{"Family":"route","Name":"Stop","Desc":"Do not travel","Amount":0,"When":{"Op":"eq","Field":"hp","N":0}}`}, false)
	if !reg.OK || !w.load(one("p1", Command{Actor: u.ID, Cards: []string{reg.Card}})).OK {
		t.Fatal(reg)
	}
	v := w.View(Viewer{Player: "p1"}).Units[u.ID]
	if len(v.Path) != 0 || v.Hint != "未启用寻路卡" {
		t.Errorf("inactive route still shown: %s %v", v.Hint, v.Path)
	}
	a, b := h.Bag[Money], u.Bag[Money]
	w.Step()
	if h.Bag[Money] != a || u.Bag[Money] != b {
		t.Errorf("refuelled with disabled route: %d/%d", h.Bag[Money], u.Bag[Money])
	}

	w = fixture(t, "tutorial")
	w.Advance(4, false)
	u = w.Units["u1"]
	if !u.Returning || !w.unload(one("p1", Command{Actor: u.ID, Card: "gather"})).OK {
		t.Fatal("lost return fixture")
	}
	v = w.View(Viewer{Player: "p1"}).Units[u.ID]
	if len(v.Path) == 0 {
		t.Fatal("loaded transport lost its locked return preview")
	}
	w.Step()
	if u.At != v.Path[0] {
		t.Fatal("preview does not match the next move")
	}
}

func TestIndependentRouteAndSight(t *testing.T) {
	w := fixture(t, "tutorial")
	u := w.Units["u1"]
	order := Command{Op: "assign", Actor: u.ID, Mode: "navigate", At: u.Source}
	if !w.Has(u, "route") {
		t.Fatal("automatic hauling lost its route dependency")
	}
	if w.Command("p1", order, false).OK {
		t.Error("logistics dependency granted an independent order")
	}
	if r := w.load(one("p1", Command{Actor: u.ID, Cards: []string{"route"}})); !r.OK || r.Chip != 2 {
		t.Fatal(r)
	}
	if !w.Command("p1", order, false).OK {
		t.Fatal("independent route refused")
	}
	origin := u.At
	w.Step()
	if u.At == origin {
		t.Fatal("enabled route did not move")
	}
	if !w.unload(one("p1", Command{Actor: u.ID, Card: "route"})).OK {
		t.Fatal("unload failed")
	}
	if v := w.View(Viewer{Player: "p1"}).Units[u.ID]; len(v.Path) != 0 {
		t.Error("unloaded route still previewed")
	}
	previous, credit := u.At, u.Bag[Money]
	w.Step()
	if u.At != previous || u.Bag[Money] != credit {
		t.Error("travel continued on a borrowed route")
	}
	if !w.Command("p1", Command{Actor: u.ID, Op: "assign", Mode: "auto"}, false).OK {
		t.Fatal("cannot resume")
	}
	w.Advance(9, false)
	if u.Trips == 0 {
		t.Fatal("default dependencies must still finish a trip")
	}

	w = fixture(t, "practice")
	a := moduleUnit(t, w, "strike", "scan")
	at := a.At.Add(Pos{4, 0})
	for i := 1; i <= 4; i++ {
		w.cell(a.At.Add(Pos{i, 0})).Values[Rock] = 0
	}
	scan := Command{Op: "scan", Actor: a.ID, At: at, Name: Money}
	if !w.visibleAt(a.Owner, at) || w.Range(a) != 3 || w.Sees(a, at) || w.Command(a.Owner, scan, false).OK {
		t.Error("shared vision or strike granted a four-tile scan")
	}
	if !w.load(one("p1", Command{Actor: a.ID, Cards: []string{"sight"}})).OK || w.Range(a) != 5 || !w.Command(a.Owner, scan, false).OK {
		t.Fatal("sight should permit the scan")
	}
	w.cell(a.At.Add(Pos{2, 0})).Values[Rock] = 1
	if w.Sees(a, at) || w.Command(a.Owner, scan, false).OK {
		t.Fatal("scan ignored rock")
	}
}

func TestModuleViewRespectsSightAndOwnership(t *testing.T) {
	w, err := New("perspective", Spec{Mode: "lab", Players: 2, Seed: 731})
	if err != nil {
		t.Fatal(err)
	}
	u := moduleUnit(t, w, "route", "strike", "scan")
	u.At = Pos{7, 0}
	w.cell(Pos{8, 0}).Values[Rock] = 2
	w.rememberBlocks(u)
	if !u.KnownBlocks[w.Index(Pos{8, 0})] {
		t.Fatal("visible barrier was not recorded")
	}
	debug := Viewer{Player: "p1", Debug: true, Vision: true, Intel: true}
	v := w.View(debug).Units[u.ID]
	if v.KnownBlocks != nil || v.Modules == nil || v.Modules.Sight != "linked" || v.Modules.Range != 3 {
		t.Fatal("wrong module projection", v.Modules)
	}
	seen := map[int]bool{}
	for _, index := range v.Modules.Visible {
		seen[index] = true
	}
	if !seen[w.Index(Pos{8, 0})] || seen[w.Index(Pos{9, 0})] {
		t.Fatal("debug vision bypassed the unit's obstruction")
	}
	debug.Player = "p2"
	other, ok := w.View(debug).Units[u.ID]
	if !ok || other.Modules != nil || other.KnownBlocks != nil {
		t.Fatal("another player's module projection or private route memory was exposed")
	}
	w.cell(Pos{8, 0}).Values[Rock] = 0
	w.rememberBlocks(u)
	if u.KnownBlocks[w.Index(Pos{8, 0})] {
		t.Fatal("reobserved open tile remained blocked")
	}
	if err := w.Validate(); err != nil {
		t.Fatal(err)
	}
	u.KnownBlocks = map[int]bool{w.Width * w.Height: true}
	if w.Validate() == nil {
		t.Fatal("out-of-range memory index accepted")
	}
}

func TestSightConditionGatesTargetingAndScan(t *testing.T) {
	w := fixture(t, "practice")
	u := moduleUnit(t, w, "strike", "scan")
	dest := u.At.Add(Pos{3, 0})
	target := w.addTarget(dest, false)
	attack := one(u.Owner, Command{Op: "attack", Actor: u.ID, Target: target.ID})
	scan := Command{Op: "scan", Actor: u.ID, At: dest, Name: Money}
	if !w.Sees(u, dest) || !w.attack(attack).OK {
		t.Fatal("weapon cannot see its own range")
	}
	reg := w.Command(u.Owner, Command{Op: "import", Actor: u.ID, Payload: `{"Family":"sight","Name":"Source","Desc":"Only at the source","Amount":0,"When":{"Op":"gt","Field":"available","N":0}}`}, false)
	if !reg.OK || !w.load(one(u.Owner, Command{Actor: u.ID, Cards: []string{reg.Card}})).OK {
		t.Fatal(reg)
	}
	beforeCredit, beforeHP := u.Bag[Money], target.HP
	if w.module(u, "sight") != "inactive" || w.Range(u) != 2 || w.Command(u.Owner, scan, false).OK || w.attack(attack).OK {
		t.Fatal("unknown sight condition was bypassed by the weapon's dependency")
	}
	w.Step()
	if u.Bag[Money] != beforeCredit || target.HP != beforeHP {
		t.Fatal("automatic fire ignored sight condition")
	}
	u.Source = u.At
	w.cell(u.At).Values[Money] = 1
	if w.Range(u) != 5 || !w.Command(u.Owner, scan, false).OK || !w.attack(attack).OK {
		t.Fatal("valid condition did not reactivate targeting")
	}
	if !w.unload(one(u.Owner, Command{Actor: u.ID, Card: reg.Card})).OK || w.Range(u) != 3 {
		t.Fatal("removing sight did not restore weapon acquisition range")
	}
}

func TestFreeMovementCannotBorrowTripRouting(t *testing.T) {
	w := fixture(t, "tutorial")
	u := w.Units["u1"]
	cmd := Command{Op: "move", Actor: u.ID, At: u.At.Add(Pos{0, 1}), Request: "manual-move"}
	start, funds := u.At, u.Bag[Money]
	if r := w.Command("p1", cmd, false); r.Queued {
		w.Step()
		if w.Results[cmd.Request].OK || u.At != start || u.Bag[Money] != funds {
			t.Error("manual step used a logistics dependency")
		}
	}
	if w.move(Intent{Rule: "manual", Player: u.Owner, Cmd: cmd}).OK {
		t.Error("settlement allowed a manual step without direct routing")
	}
	if !w.load(one("p1", Command{Actor: u.ID, Cards: []string{"route"}})).OK || !w.move(Intent{Rule: "manual", Player: u.Owner, Cmd: cmd}).OK {
		t.Error("manual move refused with routing")
	}
	w, err := New("crossing", Spec{Mode: "network", Scenario: "crossing", Players: 2, Seed: 731})
	if err != nil {
		t.Fatal(err)
	}
	u = w.Units[w.Crossing.Units["p1"]]
	if !w.unload(one("p1", Command{Actor: u.ID, Card: "route"})).OK || !w.Has(u, "route") {
		t.Fatal("expected a remaining drop dependency")
	}
	if w.Command("p1", Command{Op: "crossing", Enable: true}, false).OK || w.move(Intent{Rule: "crossing", Player: "p1", Cmd: Command{Op: "move", Actor: u.ID, At: w.Crossing.Target}}).OK {
		t.Fatal("crossing borrowed deployment routing")
	}
}

func TestRouteHintDistinguishesApproachFromAction(t *testing.T) {
	w := fixture(t, "practice")
	u := moduleUnit(t, w, "route", "strike", "gather")
	target := w.addTarget(u.At.Add(Pos{2, 0}), false)
	if !w.Command("p1", Command{Op: "assign", Mode: "attack", Target: target.ID, Actor: u.ID}, false).OK || !w.unload(one("p1", Command{Actor: u.ID, Card: "route"})).OK {
		t.Fatal("attack setup")
	}
	if w.Hint(u) == "未启用寻路卡" {
		t.Fatal("already in range")
	}
	hp := target.HP
	w.Step()
	if target.HP != hp-2 {
		t.Fatal("did not attack")
	}
	target.At = u.At.Add(Pos{4, 0})
	u.Order.At = target.At
	if w.Hint(u) != "未启用寻路卡" {
		t.Fatal("moving target now requires routing")
	}
}

func TestRouteConditionAfterRefuelling(t *testing.T) {
	for _, n := range []int{8, 9} {
		w := fixture(t, "tutorial")
		w.Advance(6, false)
		u, h := w.Units["u1"], w.Core(0)
		payload := fmt.Sprintf(`{"Family":"route","Name":"Refuel","Desc":"Leave with funds","Amount":0,"When":{"Op":"ge","Field":"balance","N":%d}}`, n)
		reg := w.Command(u.Owner, Command{Op: "import", Actor: u.ID, Payload: payload}, false)
		if !reg.OK || !w.load(one(u.Owner, Command{Actor: u.ID, Cards: []string{reg.Card}})).OK {
			t.Fatal(reg)
		}
		before, base, cash := u.At, h.Bag[Money], u.Bag[Money]
		last, why := u.Last, u.Why
		hint := w.Hint(u)
		if last != u.Last || why != u.Why || base != h.Bag[Money] || cash != u.Bag[Money] {
			t.Fatal("preview changed the unit or balance")
		}
		w.Step()
		if n == 9 {
			if hint != "未启用寻路卡" || h.Bag[Money] != base || u.Bag[Money] != cash || u.At != before {
				t.Fatal("refuel would leave routing disabled", hint)
			}
			continue
		}
		if hint != "补给行动费后出发" || u.Bag[Money] != 8 || u.At != before {
			t.Fatal("refuel blocked", hint)
		}
		w.Step()
		if u.At == before || u.Bag[Money] != 7 {
			t.Fatal("funded route did not start")
		}
	}
}

func TestDestroyedWallForgottenBeforeSightShrinks(t *testing.T) {
	w, err := New("siege", Spec{Mode: "lab", Players: 2, Seed: 731})
	if err != nil {
		t.Fatal(err)
	}
	h1, h2 := w.Core(0), w.Core(1)
	at := h2.At.Add(Pos{-4, 0})
	send := func(seat string, c Command) {
		t.Helper()
		c.Request = uidInProbe(w, c.Actor)
		r := w.Command(seat, c, false)
		if r.Queued {
			w.Step()
			r = w.Results[c.Request]
		}
		if !r.OK {
			t.Fatal(c, r)
		}
	}
	send("p2", Command{Op: "craft", Actor: h2.ID, Name: Wood})
	send("p2", Command{Op: "produce", Actor: h2.ID, Kind: "wall", At: at})
	send("p1", Command{Op: "produce", Actor: h1.ID, Kind: "worker", At: h1.At.Add(Pos{1, 0}), Amount: 60, Cards: []string{"route", "strike", "sight"}})
	u := w.Units["u2"]
	stage := at.Add(Pos{-3, 0})
	send("p1", Command{Op: "assign", Mode: "navigate", Actor: u.ID, At: stage})
	for i := 0; i < 24 && !u.Hold; i++ {
		w.Step()
	}
	if u.At != stage || !u.KnownBlocks[w.Index(at)] {
		t.Fatal("wall was not observed")
	}
	send("p1", Command{Op: "assign", Mode: "attack", Actor: u.ID, Target: "u1", At: at})
	w.Advance(w.Tick+10, false)
	if w.Occupant(at) != nil || !w.Sees(u, at) || u.KnownBlocks[w.Index(at)] {
		t.Fatal("visible clearance was not remembered")
	}
	send("p1", Command{Actor: u.ID, Op: "unload", Card: "sight"})
	send("p1", Command{Actor: u.ID, Op: "unload", Card: "strike"})
	if w.Sees(u, at) {
		t.Fatal("expected old wall tile in fog")
	}
	send("p1", Command{Actor: u.ID, Op: "assign", Mode: "navigate", At: at})
	before := u.Bag[Money]
	w.Advance(w.Tick+3, false)
	if u.At != at || u.Bag[Money] != before-3 {
		t.Fatal("path still blocked", u.At, u.Why)
	}
}
