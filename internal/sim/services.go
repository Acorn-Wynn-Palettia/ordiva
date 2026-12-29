package sim

import (
	"maps"
	"slices"
)

// Ports reference visible card entries, never positions in Entity.Cards.
// Lost connections stay empty. Reattaching a card is a separate paid load.
type Services struct {
	Mode    string
	OwnerID string `json:",omitempty"`
	Ports   map[int]string
	Params  map[string]Stock `json:",omitempty"`
	Run     *FlowRun         `json:",omitempty"`
	Last    *FlowReceipt     `json:",omitempty"`
}

func (w *World) canRun(s *Services) bool {
	entry := w.Cards[s.Ports[0]].entry(0)
	return entry != nil && len(entry.Inputs) == 0
}

func (w *World) rewire(e *Entity, combined, add []string, replace bool) (*Services, error) {
	if e.Services == nil && !slices.ContainsFunc(add, func(id string) bool { return w.Cards[id].Flow != nil }) {
		return nil, nil
	}
	s := &Services{Mode: "STATIC", Ports: map[int]string{}, Params: map[string]Stock{}}
	hadMain := false
	if old := e.Services; old != nil {
		s.Mode, s.OwnerID, s.Last = old.Mode, old.OwnerID, old.Last
		hadMain = w.canRun(old)
		for port, id := range old.Ports {
			if slices.Contains(combined, id) {
				s.Ports[port] = id
			}
		}
		for id, values := range old.Params {
			if slices.Contains(combined, id) {
				s.Params[id] = values
			}
		}
	}
	assigned := map[int]bool{}
	for _, id := range add {
		c := w.Cards[id]
		if c.Flow == nil {
			continue
		}
		if !w.supportsFlow(e) {
			return nil, errAccess
		}
		for _, entry := range c.Flow.Entries {
			port := entry.Port
			if assigned[port] || e.Services != nil && e.Services.Ports[port] != "" && !replace {
				return nil, errWiring
			}
			s.Ports[port] = id
			assigned[port] = true
		}
	}
	if !slices.ContainsFunc(combined, func(id string) bool { return w.Cards[id].Flow != nil }) {
		return nil, nil
	}
	if !w.canRun(s) {
		s.Mode = "STATIC"
	} else if !hadMain {
		s.Mode = "MAIN"
	}
	return s, nil
}

func checkParams(c Card, values Stock) bool {
	if c.Flow == nil || len(values) > len(c.Flow.Params) {
		return false
	}
	for k, v := range values {
		if !inNumberRange(v) || !slices.ContainsFunc(c.Flow.Params, func(p FlowParam) bool { return p.Name == k }) {
			return false
		}
	}
	return true
}

// The seat and the home base are not aliases for OWNER. Losing the target
// leaves an unresolved address rather than selecting a different unit.
func (w *World) configureServices(e *Entity, c Command) Result {
	s := e.Services
	if s == nil || !w.supportsFlow(e) {
		return No(errBinding.Error())
	}
	if c.Op == "parameters" {
		if !slices.Contains(e.Cards, c.Card) || !checkParams(w.Cards[c.Card], c.Goods) {
			return No(errParams.Error())
		}
		if s.Params == nil {
			s.Params = map[string]Stock{}
		}
		if len(c.Goods) == 0 {
			delete(s.Params, c.Card)
		} else {
			s.Params[c.Card] = maps.Clone(c.Goods)
		}
		// A trace describes the old bindings. The actual settlement still stands.
		s.Run = nil
		return Yes("已更新此实体的卡片参数")
	}
	if c.Mode != "STATIC" && (c.Mode != "MAIN" || !w.canRun(s)) {
		return No(errBinding.Error())
	}
	if c.Target != "" {
		target := w.Units[c.Target]
		if target == e || !target.Owns(e.Owner) || !w.supportsFlow(target) {
			return No(errBinding.Error())
		}
	}
	s.Mode, s.OwnerID, s.Run = c.Mode, c.Target, nil
	return Yes("已更新运行模式与所属实体")
}

func (w *World) validateServices(e *Entity) error {
	s := e.Services
	if s == nil {
		for _, id := range e.Cards {
			if w.Cards[id].Flow != nil {
				return errBinding
			}
		}
		return nil
	}
	active := *e
	active.Disabled = false
	if w.DSLVersion != flowFormat || !w.supportsFlow(&active) || len(e.Cards) > 12 || len(s.Ports) > maxPort+1 || s.OwnerID == e.ID || len(s.OwnerID) > 96 || s.Mode != "STATIC" && (s.Mode != "MAIN" || !w.canRun(s)) {
		return errBinding
	}
	if peer := w.Units[s.OwnerID]; peer != nil && !peer.Owns(e.Owner) {
		return errBinding
	}
	found := false
	families := map[string]bool{}
	for _, id := range e.Cards {
		c := w.Cards[id]
		if c.Flow != nil {
			if families[c.Family] {
				return errBinding
			}
			families[c.Family] = true
			found = true
		}
	}
	if !found {
		return errBinding
	}
	for port, id := range s.Ports {
		if !slices.Contains(e.Cards, id) || w.Cards[id].entry(port) == nil {
			return errBinding
		}
	}
	for id, values := range s.Params {
		if !slices.Contains(e.Cards, id) || !checkParams(w.Cards[id], values) {
			return errParams
		}
	}
	if s.Run != nil && len(s.Run.Steps) > maxRunSteps {
		return errBinding
	}
	return nil
}

// Try the actual entry in an isolated next tick. Registration, wiring,
// other actors' actions, audit and receipts all belong to the clone.
func (w *World) previewFlow(i Intent) Result {
	c := i.Cmd
	if !w.Sandbox() || w.ClockHidden || !w.supportsFlow(w.Units[c.Actor]) {
		return No("试跑需要可读时钟的试验世界")
	}
	clone := w.Clone()
	e := clone.Units[c.Actor]
	i.Cmd.Op, i.Cmd.Request = "compose", ""
	r := clone.registerCandidate(i)
	if !r.OK {
		return No(r.Message)
	}
	add := []string{r.Card}
	combined := replaceCards(clone, e.Cards, add)
	services, err := clone.rewire(e, combined, add, true)
	if err != nil {
		return No(err.Error())
	}
	if !clone.canRun(services) || e.Hold || e.Order != nil || slices.ContainsFunc(clone.Pending, func(it Intent) bool { return it.Cmd.Actor == e.ID }) {
		return No("试跑需要无参端口 0，请先恢复自动并结清手动指令")
	}
	services.Mode = "MAIN"
	e.Services, e.Cards = services, combined
	clone.Step()
	if services.Run == nil {
		return No("本步没有运行入口")
	}
	return Result{OK: true, Message: "隔离试跑完成，实际世界未变化", Preview: services.Run}
}
