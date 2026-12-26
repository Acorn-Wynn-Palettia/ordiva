package sim

import (
	"reflect"
	"strings"
	"testing"
)

const returnDraft = `{"Family":"return","Name":"Haul 30","Desc":"Deliver thirty credits","Amount":30,"When":{"Op":"ge","Field":"cargo","N":30}}`

func TestTwoSourcesShareCardRegistration(t *testing.T) {
	var cards []Card
	for _, cmd := range []Command{{Op: "import", Actor: "u1", Payload: returnDraft}, {Op: "generate", Mode: "player", Actor: "u1", Payload: returnDraft}} {
		w := fixture(t, "tutorial")
		p, u := w.Players["p1"], w.Units["u1"]
		spent, generated, imported := 0, 0, 1
		if cmd.Op == "import" {
			p.Token = 0
		} else {
			spent, generated, imported = 3, 1, 0
		}
		before := p.Token
		reg := w.Command("p1", cmd, false)
		if !reg.OK || reg.Token != spent || reg.Chip != 0 || reg.Cost != 0 || p.Token != before-spent || p.Chip != 6 || p.Generated != generated || p.Imported != imported || len(w.Cache) > 0 || w.Stats["生成"] != generated || w.Stats["导入"] != imported {
			t.Fatal(reg, p)
		}
		card := w.Cards[reg.Card]
		if card.Owner != "p1" || card.Version != 2 || card.Do != "haul" || card.ID != "p1/return/2" || w.Has(u, "haul") || !reflect.DeepEqual(card.Uses, []string{"route", "scan"}) {
			t.Fatal(card)
		}
		card.Source = ""
		cards = append(cards, card)
		if r := w.load(one("p1", Command{Op: "load", Actor: "u1", Cards: []string{reg.Card}})); !r.OK || r.Chip != 2 || r.Token != 0 || r.Cost != 0 {
			t.Fatal(r)
		}
		w.Advance(6, false)
		if w.Stats["已交付"] != 30 || p.Token != before-spent || p.Chip != 4 || p.TokenSpent != spent || p.ChipSpent != 6 {
			t.Fatal(w.Stats, p)
		}
		if err := w.Clone().Validate(); err != nil {
			t.Fatal(err)
		}
	}
	if !reflect.DeepEqual(cards[0], cards[1]) {
		t.Fatal(cards)
	}
}

func TestUntrustedCardOutput(t *testing.T) {
	change := func(from, to string) string { return strings.Replace(returnDraft, from, to, 1) }
	deep := `{"Op":"always"}`
	for j := 0; j < 7; j++ {
		deep = `{"Op":"and","Args":[{"Op":"always"},` + deep + `]}`
	}
	invalid := []string{
		"", returnDraft + " {}", strings.Repeat(" ", 8193) + returnDraft,
		change(`"Name"`, `"Owner":"p2","Name"`), change(`"Name"`, `"name"`),
		change(`"Name"`, `"Name":"X","Name"`), change(`"Name"`, `"Action":"move","Name"`),
		change(`"Name"`, `"Uses":["engine/tick"],"Name"`), change(`"Name"`, `"Do":"write","Name"`),
		change(`"Family"`, `"Scope":"T4","Family"`), change(`"return"`, `"beacon"`),
		change(`"return"`, `"issue"`), change(`"return"`, `"factory"`), change(`"return"`, `"wall"`),
		change(`"Amount":30`, `"Amount":1000`), change(`"Amount":30`, `"Amount":0`),
		change(`"N":30`, `"N":null`), change(`"N":30`, `"N":3.5`), change(`"N":30`, `"N":-1`),
		change(`"N":30`, `"N":1,"N":30`), change(`"N":30`, `"N":30,"Args":[]`),
		change(`"cargo"`, `"tick"`), change(`"cargo"`, `"apiKey"`), change(`"ge"`, `"eval"`),
		change(`{"Op":"ge","Field":"cargo","N":30}`, deep),
	}
	for _, cmd := range []Command{{Op: "import", Actor: "u1"}, {Op: "generate", Mode: "player", Actor: "u1"}} {
		w := fixture(t, "tutorial")
		w.ClockHidden = true
		p := w.Players["p1"]
		before := *p
		for j, raw := range invalid {
			cmd.Payload = raw
			r := w.Command("p1", cmd, false)
			if r.OK || r.Card != "" || r.Token != 0 || r.Chip != 0 || *p != before || len(w.Cards) != len(Presets()) {
				t.Fatal(cmd.Op, j, r)
			}
		}
	}
}

func TestCandidateOwnerAndScope(t *testing.T) {
	w := fixture(t, "network")
	cmd := Command{Actor: "h2", Op: "import", Payload: `{"Family":"factory","Name":"Save","Desc":"Reproduce","Amount":55,"When":{"Op":"ge","Field":"balance","N":170}}`}
	if w.Command("p1", cmd, false).OK {
		t.Fatal("forged actor")
	}
	ledger := w.Players["p2"]
	ledger.Chip = 0
	r := w.Command("p2", cmd, false)
	if !r.OK || ledger.Token != 40 || ledger.Imported != 1 || w.load(one("p2", Command{Actor: "h2", Cards: []string{r.Card}})).OK {
		t.Fatal(r)
	}
	if _, ok := w.View(Viewer{Player: "p1", Debug: true, Vision: true, Intel: true}).Cards[r.Card]; ok {
		t.Fatal("another player's draft disclosed")
	}
	if w.load(one("p1", Command{Actor: "h1", Cards: []string{r.Card}})).OK {
		t.Fatal("loaded another player's card")
	}
	cmd.Payload = strings.Replace(cmd.Payload, "balance", "cargo", 1)
	if w.Command("p2", cmd, false).OK {
		t.Fatal("T3 cannot evaluate mobile cargo")
	}
}

func TestLoadChecksDestinationFields(t *testing.T) {
	w := fixture(t, "tutorial")
	h, p := w.Core(0), w.Players["p1"]
	h.Bag[Money], h.Bag[Stone], p.Chip = 200, 1, 30
	built := w.produce(one("p1", Command{Actor: h.ID, Kind: "tower", At: h.At.Add(Pos{-1, 0})}))
	if !built.OK {
		t.Fatal(built)
	}
	tower := w.Units[built.ID]
	payload := `{"Family":"strike","Name":"Guard","Desc":"Condition","Amount":0,"When":{"Op":"and","Args":[{"Op":"always"},{"Op":"gt","Field":"hp","N":0}]}}`
	register := func(field string) string {
		t.Helper()
		r := w.Command("p1", Command{Op: "import", Actor: "u1", Payload: strings.Replace(payload, "hp", field, 1)}, false)
		if !r.OK {
			t.Fatal(r)
		}
		return r.Card
	}
	load := func(actor, id string) Result {
		return w.load(one("p1", Command{Op: "load", Actor: actor, Cards: []string{id}}))
	}
	for _, field := range []string{"cargo", "available"} {
		id := register(field)
		chips, spent, loaded := p.Chip, p.ChipSpent, p.Loaded
		old := append([]string(nil), tower.Cards...)
		if r := load(tower.ID, id); r.OK || r.Chip != 0 || p.Chip != chips || p.ChipSpent != spent ||
			p.Loaded != loaded || !reflect.DeepEqual(tower.Cards, old) {
			t.Fatal("tower accepted a mobile-only condition or changed inventory", field, r)
		}
		if r := load("u1", id); !r.OK || r.Chip != 2 {
			t.Fatal("mobile actor should still be able to load this card", r)
		}
	}
	if r := load(tower.ID, register("hp")); !r.OK || r.Chip != 2 {
		t.Fatal("legal replacement failed", r)
	}
}
