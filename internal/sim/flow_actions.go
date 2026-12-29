package sim

// Only the native service at the world's actual origin can call core. No
// opcode takes an actor, player, result, fee or intent from the client.
func validCoreRequest(scope string, port, arity int) bool {
	switch port {
	case 3:
		return scope == "T2" && arity == 3 // offer, amount, reserve
	case 4:
		return (scope == "T1" || scope == "T3") && arity == 3 // x, y, hold/resume
	case 5:
		return scope == "T2" && arity == 3 // destination x, y, radius
	case 6:
		return scope == "T2" && arity == 1 // amount to collect
	case 7:
		return scope == "T2" && arity == 2 // offer, amount to withdraw
	}
	return false
}

// This data lives only between plan and resolve within the same tick.
type flowAction struct {
	run     *FlowRun
	reserve int
}

func (w *World) canServiceCollect(u *Entity, amount int) bool {
	gather := w.Equipped(u, "gather")
	return u.At == u.Source && amount > 0 && gather != nil && amount <= gather.Amount && w.Has(u, "gather")
}

func (f *flowFrame) core(provider *Entity, port int, args []flowValue) flowValue {
	w, u := f.world, f.actor
	if provider != w.Units["world"] || !provider.Active() || !validCoreRequest(u.Level, port, len(args)) || !u.Active() || u.Hold || u.Order != nil || f.busy[u.ID] || u.SpawnTick >= w.Tick {
		return state("denied")
	}
	for _, arg := range args {
		if arg.status != "number" {
			return state("unknown")
		}
	}
	c := Command{Actor: u.ID, At: u.At}
	action := &flowAction{run: f.run}
	switch port {
	case 3, 7:
		if port == 3 && args[0].offer != "receive" || port == 7 && args[0].offer != "fund" {
			return state("denied")
		}
		// Only a direct reply from the selected recipient can identify it. A
		// number calculated locally, or forwarded by an intermediary, cannot.
		h := w.Units[args[0].provider]
		amount := args[1].n
		if !h.Active() || !h.Core() || !h.Owns(u.Owner) || u.At.Dist(h.At) > 1 || !w.Sight(u.At, h.At) || amount < 1 || amount > args[0].n {
			return state("denied")
		}
		c.Op, c.Amount, c.Item, c.Target, c.At = "withdraw", amount, Money, h.ID, h.At
		// A funding offer states how much of the observed balance may leave.
		// Concurrent withdrawals against the same balance must respect it too.
		action.reserve = max(0, h.Bag[Money]-args[0].n)
		if port == 3 {
			action.reserve = args[2].n
			if action.reserve < 0 || u.Cargo < amount || u.Bag[Money]-amount-w.Cost() < action.reserve {
				return state("denied")
			}
			c.Op = "deposit"
		}
	case 4:
		c.At = Pos{args[0].n, args[1].n}
		switch args[2].n {
		case 1:
			c.Mode = "hold"
		case 2:
			c.Mode = "resume"
		default:
			return state("denied")
		}
		if w.RoomID(u.At) != w.RoomID(c.At) {
			return state("denied")
		}
		if u.Level == "T1" {
			if u.At != c.At || !w.supportsFlow(u) {
				return state("denied")
			}
			c.Op, c.Target, c.Name = "write", u.Home, Signal
		} else {
			c.Op, c.Targets = "regulate", []Pos{c.At}
		}
	case 5:
		goal, radius := Pos{args[0].n, args[1].n}, args[2].n
		h := w.Units[u.Home]
		trip := goal == u.Source && radius == 0 && w.Has(u, "gather") || h.Active() && h.At == goal && radius == 1 && w.Equipped(u, "haul") != nil
		if !w.In(goal) || radius < 0 || radius > 1 || !(trip && w.canFollowRoute(u) || w.canRoute(u, "navigate")) {
			return state("denied")
		}
		path := w.plannedRoute(u, u.At, goal, radius)
		if path == nil {
			return state("denied")
		}
		if len(path) == 0 {
			return state("none")
		}
		c.Op, c.At = "move", path[0]
	case 6:
		if !w.canServiceCollect(u, args[0].n) {
			return state("denied")
		}
		c.Op, c.Amount, c.Item = "collect", args[0].n, Money
	}
	// Publication is explicit. Later refusal, a local fault or a return with
	// no value cannot roll back this independent request. No stock changes yet.
	*f.intents = append(*f.intents, Intent{Player: u.Owner, Cmd: c, Rule: f.card.ID, flow: action})
	f.busy[u.ID] = true
	return state("accepted")
}

func (w *World) checkServiceAction(i Intent, u *Entity) bool {
	if !w.Units["world"].Active() || !w.supportsFlow(u) || u.Services == nil {
		return false
	}
	c := i.Cmd
	if c.Op == "collect" && !w.canServiceCollect(u, c.Amount) {
		return false
	}
	if c.Op == "deposit" || c.Op == "withdraw" {
		target := w.Units[c.Target]
		if !target.Active() || !target.Core() || target.At != c.At || !target.Owns(u.Owner) {
			return false
		}
		if c.Op == "deposit" && (u.Cargo < c.Amount || u.Bag[Money]-c.Amount-w.Cost() < i.flow.reserve) {
			return false
		}
		if c.Op == "withdraw" && target.Bag[Money]-c.Amount < i.flow.reserve {
			return false
		}
	}
	return true
}

func (w *World) finishService(i Intent, result Result) {
	if i.flow == nil {
		return
	}
	c := i.Cmd
	receipt := FlowReceipt{Actor: c.Actor, Action: c.Op, Tick: w.Tick, Seq: result.Seq, Reason: result.Message, Amount: c.Amount, Fee: result.Cost, OK: result.OK}
	if u := w.Units[c.Actor]; u != nil && u.Services != nil {
		u.Services.Last = &receipt
	}
	i.flow.run.Settled = append(i.flow.run.Settled, receipt)
}

// Scheduled runs start afresh. Manual commands have already reserved their
// actors. Competing service requests use the same rotating priority as resolve.
func (w *World) runServices(roots []string, busy map[string]bool, intents *[]Intent) {
	if len(roots) == 0 {
		return
	}
	w.sortActors(roots)
	for _, id := range roots {
		u := w.Units[id]
		run := &FlowRun{Root: id, Tick: w.Tick}
		vm := flowVM{world: w, busy: busy, intents: intents, run: run, stack: map[flowPort]bool{}}
		result := vm.call(u, u, 0, nil)
		run.Status, run.Value = result.status, result.n
		u.Services.Run = run
	}
}
