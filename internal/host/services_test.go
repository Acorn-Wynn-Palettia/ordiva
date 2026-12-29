//go:build !js

package host

import (
	"testing"

	"ordiva/internal/sim"
)

func TestServiceCardSurvivesRestart(t *testing.T) {
	dir := t.TempDir()
	now := int64(12100)
	s, k := testServer(t, dir, &now)
	id := s.active
	if s.worlds[id].World.DSLVersion != "card-1" {
		t.Fatal("expected legacy tutorial")
	}
	const payload = `{"Format":"card-2","Name":"Observation","Desc":"Local input","Params":[{"Name":"size","Value":24}],"Entries":[{"Port":0,"Access":"local","Inputs":[],"Steps":[{"Op":"return","Args":["$size"]}]}]}`
	register := Request{World: id, ID: "registerflow", Cmd: sim.Command{Op: "generate", Mode: "player", Actor: "u1", Payload: payload}}
	r := s.Act(k, register)
	if !r.OK || r.Token != 3 {
		t.Fatal(r)
	}
	load := Request{World: id, ID: "installflow", Cmd: sim.Command{Op: "load", Actor: "u1", Cards: []string{r.Card}}}
	if x := s.Act(k, load); !x.OK || x.Chip != 2 {
		t.Fatal(x)
	}
	config := Request{World: id, ID: "settingsflow", Cmd: sim.Command{Op: "parameters", Actor: "u1", Card: r.Card, Goods: sim.Stock{"size": 26}}}
	if x := s.Act(k, config); !x.OK {
		t.Fatal(x)
	}
	step := Request{World: id, ID: "runflow01", Cmd: sim.Command{Op: "step", Amount: 1}}
	if x := s.Act(k, step); !x.OK {
		t.Fatal(x)
	}
	if err := s.Close(); err != nil {
		t.Fatal(err)
	}
	s, k = testServer(t, dir, &now)
	defer s.Close()
	if dup := s.Act(k, register); dup.Card != r.Card || !dup.OK {
		t.Fatal(dup)
	}
	if dup := s.Act(k, load); !dup.OK || dup.Chip != 2 {
		t.Fatal(dup)
	}
	w := s.worlds[id].World
	u, p := w.Units["u1"], w.Players["p1"]
	if w.DSLVersion != "card-2" || u.Services == nil || u.Services.Run.Value != 26 || w.Cards[r.Card].Flow.Params[0].Value != 24 || p.Token != 7 || p.Chip != 4 || w.Tick != 2 {
		t.Fatal(u, p, w.Tick)
	}
	step.ID = "runflow02"
	if x := s.Act(k, step); !x.OK || s.worlds[id].World.Units["u1"].Services.Run.Value != 26 {
		t.Fatal(x)
	}
}
