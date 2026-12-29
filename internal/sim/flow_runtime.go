package sim

import (
	"fmt"
	"strconv"
	"strings"
)

// Limits apply across all nested calls, including a wide, acyclic call tree.
// No wall clock, goroutine or external provider is involved in a tick.
const maxRunSteps = 128
const maxCalls = 24

type FlowRun struct {
	Tick    int
	Root    string
	Status  string
	Value   int
	Fault   string `json:",omitempty"`
	Steps   []FlowTrace
	Settled []FlowReceipt `json:",omitempty"`
}
type FlowTrace struct {
	Actor, Card, Path, Op string
	Port, Depth           int
	To, Provider, As      string   `json:",omitempty"`
	Args                  []string `json:",omitempty"`
	Status                string
	Value                 int
}
type FlowReceipt struct {
	Actor, Action, Reason  string
	Tick, Seq, Amount, Fee int
	OK                     bool
}
type flowValue struct {
	status string
	n      int
	// Set only by POS, never supplied in a candidate or a plain integer.
	provider, offer string
}

func number(n int) flowValue   { return flowValue{status: "number", n: n} }
func state(s string) flowValue { return flowValue{status: s} }
func truth(b bool) flowValue {
	if b {
		return number(1)
	}
	return number(0)
}
func (v flowValue) label() string {
	if v.status == "number" {
		return strconv.Itoa(v.n)
	}
	return v.status
}

type flowVM struct {
	world   *World
	busy    map[string]bool
	intents *[]Intent
	run     *FlowRun
	calls   int
	stack   map[flowPort]bool
}
type flowPort struct {
	id   string
	port int
}
type flowFrame struct {
	*flowVM
	actor, caller *Entity
	card          Card
	entry         *FlowEntry
	vars          map[string]flowValue
	reads         map[string]flowValue
}

func (v *flowVM) fault(code string) flowValue {
	if v.run.Fault == "" {
		v.run.Fault = code
	}
	return state("fault")
}

func (v *flowVM) call(caller, target *Entity, port int, args []flowValue) flowValue {
	if !target.Active() || target.Services == nil || !target.Owns(caller.Owner) || target.T2() && target.SpawnTick >= v.world.Tick {
		return state("unavailable")
	}
	card := v.world.Cards[target.Services.Ports[port]]
	entry := card.entry(port)
	if entry == nil || caller != target && entry.Access != "team" {
		return state("unavailable")
	}
	if len(args) != len(entry.Inputs) {
		return state("denied")
	}
	key := flowPort{target.ID, port}
	if v.stack[key] {
		return v.fault("cycle")
	}
	v.calls++
	if len(v.stack) >= 10 || v.calls > maxCalls {
		return v.fault("limit")
	}
	v.stack[key] = true
	defer delete(v.stack, key)
	f := flowFrame{flowVM: v, actor: target, caller: caller, card: card, entry: entry, vars: map[string]flowValue{}, reads: map[string]flowValue{}}
	for i, k := range entry.Inputs {
		input := args[i]
		// Replies convey data. They do not delegate a caller's trading authority.
		input.provider, input.offer = "", ""
		f.vars[k] = input
	}
	for _, p := range card.Flow.Params {
		n, ok := target.Services.Params[card.ID][p.Name]
		if !ok {
			n = p.Value
		}
		f.vars["$"+p.Name] = number(n)
	}
	result, _ := f.steps(entry.Steps, "")
	return result
}

func (f *flowFrame) read(a string) flowValue {
	if v, ok := f.vars[a]; ok {
		return v
	}
	if strings.HasPrefix(a, "@") {
		if value, ok := f.reads[a]; ok {
			return value
		}
		value := f.observe(a)
		f.reads[a] = value
		return value
	}
	n, err := strconv.Atoi(a)
	if err != nil {
		return f.fault("operand")
	}
	return number(n)
}

func (f *flowFrame) observe(field string) flowValue {
	w, u := f.world, f.actor
	switch field {
	case "@balance":
		return number(u.Bag[Money])
	case "@free":
		return number(w.free(u.Bag, Money))
	case "@fee":
		return number(w.Cost())
	case "@hp":
		return number(u.HP)
	case "@x":
		return number(u.At.X)
	case "@y":
		return number(u.At.Y)
	case "@callerX":
		return number(f.caller.At.X)
	case "@callerY":
		return number(f.caller.At.Y)
	case "@last", "@lastAmount":
		if last := u.Services.Last; last != nil {
			if field == "@last" {
				return truth(last.OK)
			}
			if last.OK {
				return number(last.Amount)
			}
			return number(0)
		}
	case "@tick":
		if !w.ClockHidden {
			return number(w.Tick)
		}
	case "@cargo":
		return number(u.Cargo)
	case "@sourceX":
		return number(u.Source.X)
	case "@sourceY":
		return number(u.Source.Y)
	case "@available":
		if facts := w.facts(u); !facts.Unknown {
			return number(facts.Available)
		}
	case "@homeX", "@homeY", "@toHome", "@toSource":
		h := w.Units[u.Home]
		if !h.Active() || !h.Owns(u.Owner) {
			break
		}
		if field == "@homeX" {
			return number(h.At.X)
		}
		if field == "@homeY" {
			return number(h.At.Y)
		}
		to, radius := h.At, 1
		if field == "@toSource" {
			to, radius = u.Source, 0
		}
		if w.canFollowRoute(u) {
			if path := w.plannedRoute(u, u.At, to, radius); path != nil {
				return number(len(path))
			}
		}
	}
	return state("unknown")
}

// A statement consumes already bound values. Referencing one reply twice
// never invokes the service again.
func (f *flowFrame) compute(op string, a []flowValue) flowValue {
	x := a[0]
	switch op {
	case "set":
		return x
	case "known":
		return truth(x.status == "number")
	case "denied":
		return truth(x.status == "denied")
	case "accepted":
		return truth(x.status == "accepted")
	case "failed":
		return truth(x.status == "unavailable" || x.status == "fault")
	case "none":
		return truth(x.status == "none")
	}
	for _, arg := range a {
		if arg.status != "number" {
			return state("unknown")
		}
	}
	if op == "not" {
		return truth(x.n == 0)
	}
	left, right := x.n, a[1].n
	switch op {
	case "eq":
		return truth(left == right)
	case "lt":
		return truth(left < right)
	case "le":
		return truth(left <= right)
	case "gt":
		return truth(left > right)
	case "ge":
		return truth(left >= right)
	case "and":
		return truth(left != 0 && right != 0)
	case "or":
		return truth(left != 0 || right != 0)
	case "min":
		return number(min(left, right))
	case "max":
		return number(max(left, right))
	case "add", "sub":
		n := left + right
		if op == "sub" {
			n = left - right
		}
		if !inNumberRange(n) {
			return f.fault("overflow")
		}
		return number(n)
	}
	return f.fault("opcode")
}

func (f *flowFrame) steps(steps []FlowStep, prefix string) (flowValue, bool) {
	for index, s := range steps {
		if len(f.run.Steps) >= maxRunSteps {
			return f.fault("limit"), true
		}
		path := prefix + strconv.Itoa(index+1)
		args := make([]flowValue, len(s.Args))
		trace := FlowTrace{Actor: f.actor.ID, Card: f.card.ID, Port: f.entry.Port, Depth: len(f.stack) - 1, Path: path, Op: s.Op, As: s.As}
		for j, token := range s.Args {
			args[j] = f.read(token)
			trace.Args = append(trace.Args, args[j].label())
		}
		line := len(f.run.Steps)
		f.run.Steps = append(f.run.Steps, trace)
		value := state("none")
		done := false
		switch s.Op {
		case "return":
			done = true
			if len(args) == 1 {
				value = args[0]
			}
		case "reject":
			done = true
			value = state("denied")
		case "pos":
			trace.To = fmt.Sprintf("%s:%d", s.To, *s.Port)
			value, trace.Provider = f.pos(s.To, *s.Port, args)
		case "if":
			branch, label := s.Then, "then"
			if args[0].status != "number" {
				branch, label = s.Unknown, "unknown"
				if len(branch) == 0 {
					value, done = state("unknown"), true
				}
			} else if args[0].n == 0 {
				branch, label = s.Else, "else"
			}
			trace.Status = label
			if !done {
				value, done = f.steps(branch, path+"."+label+".")
			}
		default:
			value = f.compute(s.Op, args)
		}
		if trace.Status == "" {
			trace.Status, trace.Value = value.status, value.n
		}
		f.run.Steps[line] = trace
		if f.run.Fault != "" {
			return state("fault"), true
		}
		if done {
			return value, true
		}
		if s.As != "" {
			f.vars[s.As] = value
		}
	}
	return state("none"), false
}

func (f *flowFrame) pos(to string, port int, args []flowValue) (flowValue, string) {
	w, u := f.world, f.actor
	var target *Entity
	switch to {
	case "LOCAL":
		target = u
	case "OWNER":
		target = w.Units[u.Services.OwnerID]
	case worldAddress:
		world := w.Units["world"]
		if !world.Active() || world.At != (Pos{}) || world.Level != "T4" {
			return state("unavailable"), ""
		}
		return f.core(world, port, args), world.ID
	default:
		level, at, ok := parseAddress(to)
		if !ok {
			return state("unavailable"), ""
		}
		for _, unit := range w.Units {
			if unit.Level != level || unit.At != at || !unit.Owns(u.Owner) || !unit.Active() {
				continue
			}
			if target != nil {
				return state("unavailable"), ""
			}
			target = unit
		}
	}
	reply := f.call(u, target, port, args)
	if reply.status == "unavailable" {
		return reply, ""
	}
	reply.provider, reply.offer = target.ID, ""
	if entry := w.Cards[target.Services.Ports[port]].entry(port); entry != nil {
		reply.offer = entry.Offer
	}
	return reply, target.ID
}
