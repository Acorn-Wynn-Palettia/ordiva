package sim

// card-2 is an opt-in format. The exact same entries are edited, displayed,
// persisted and interpreted. No executable code or inferred behavior is loaded.
import (
	"bytes"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"maps"
	"reflect"
	"regexp"
	"slices"
	"strconv"
	"strings"
	"unicode/utf8"
)

const (
	flowFormat    = "card-2"
	worldAddress  = "(0,0,0,0,0)"
	maxFlowNumber = 1_000_000
	maxPort       = 63
)

type Flow struct {
	Params  []FlowParam
	Entries []FlowEntry
}
type FlowParam struct {
	Name  string
	Value int
}
type FlowEntry struct {
	Port   int
	Access string
	Offer  string `json:",omitempty"`
	Inputs []string
	Steps  []FlowStep
}
type FlowStep struct {
	Op                  string
	Args                []string
	As, To              string     `json:",omitempty"`
	Port                *int       `json:",omitempty"`
	Then, Else, Unknown []FlowStep `json:",omitempty"`
}
type flowCandidate struct {
	Format, Name, Desc string
	Flow
}

var (
	errFlow      = errors.New("服务卡结构无效，请检查格式、端口、步骤和参数")
	errOperand   = errors.New("步骤引用了未定义的值或无权读取的字段")
	errAccess    = errors.New("此服务不适用于当前实体或调用无权访问的世界端口")
	errWiring    = errors.New("服务端口冲突，请明确选择替换或使用其他端口")
	errBinding   = errors.New("请检查装载的服务卡、入口和所属实体")
	errParams    = errors.New("请只调整此卡已声明的参数，数值范围为正负一百万")
	flowName     = regexp.MustCompile(`^[a-z][a-zA-Z0-9_]{0,23}$`)
	fixedAddress = regexp.MustCompile(`^(T[123])@(-?[0-9]{1,4}),(-?[0-9]{1,4})$`)
)

// Reject duplicate members before decoding into Go fields. Comparing the
// canonical JSON trees afterwards also rejects aliases, nulls, extra fields,
// omitted required zeroes and lossy conversions, independent of key order.
func uniqueJSON(d *json.Decoder, depth int) bool {
	if depth > 20 {
		return false
	}
	tok, err := d.Token()
	if err != nil || tok == nil {
		return false
	}
	delim, ok := tok.(json.Delim)
	if !ok {
		return true
	}
	keys := map[string]bool{}
	for d.More() {
		if delim == '{' {
			key, err := d.Token()
			s, ok := key.(string)
			if err != nil || !ok || keys[s] {
				return false
			}
			keys[s] = true
		}
		if !uniqueJSON(d, depth+1) {
			return false
		}
	}
	_, err = d.Token()
	return err == nil
}
func parseFlow(raw string, scope string) (Card, error) {
	if len(raw) > 8192 || !utf8.ValidString(raw) {
		return Card{}, invalidCandidate
	}
	dec := json.NewDecoder(strings.NewReader(raw))
	if !uniqueJSON(dec, 0) {
		return Card{}, invalidCandidate
	}
	if _, err := dec.Token(); err != io.EOF {
		return Card{}, invalidCandidate
	}
	var draft flowCandidate
	if json.Unmarshal([]byte(raw), &draft) != nil || draft.Format != flowFormat || !validLabel(draft.Name) || !validLabel(draft.Desc) || len(draft.Entries) == 0 {
		return Card{}, errFlow
	}
	canonical, err := json.Marshal(draft)
	var left, right any
	if err != nil || json.Unmarshal([]byte(raw), &left) != nil || json.Unmarshal(canonical, &right) != nil || !reflect.DeepEqual(left, right) {
		return Card{}, invalidCandidate
	}
	return Card{Name: draft.Name, Desc: draft.Desc, Version: 1, Scope: scope, Do: "pos", Family: draft.family(scope), Flow: &draft.Flow}, nil
}

// Family is only a library revision series. The lowest declared port keeps
// the series independent of visual ordering. Active wiring lives on the unit.
func (f *Flow) family(scope string) string {
	n := maxPort
	for _, entry := range f.Entries {
		n = min(n, entry.Port)
	}
	return fmt.Sprintf("pos-%s-%d", scope, n)
}
func (c Card) entry(port int) *FlowEntry {
	if c.Flow != nil {
		for i := range c.Flow.Entries {
			if c.Flow.Entries[i].Port == port {
				return &c.Flow.Entries[i]
			}
		}
	}
	return nil
}
func inNumberRange(n int) bool       { return n >= -maxFlowNumber && n <= maxFlowNumber }
func validFlowName(name string) bool { return flowName.MatchString(name) && !reserved(name) }
func (w *World) supportsFlow(e *Entity) bool {
	return e.Active() && (e.Core() || e.T2() && !e.Fixed || w.Mode == "lab" && e.Level == "T1" && e.Binding == w.signalAddress(e.At) && w.Binds[e.Binding].ID == e.ID && slices.Contains(e.Cards, "beacon"))
}
func (w *World) flowFields(level string, stored bool) []string {
	fields := []string{"balance", "hp", "free", "fee", "x", "y", "last", "lastAmount", "callerX", "callerY"}
	if stored || !w.ClockHidden {
		fields = append(fields, "tick")
	}
	if level == "T2" {
		fields = append(fields, "cargo", "available", "sourceX", "sourceY", "homeX", "homeY", "toHome", "toSource")
	}
	return fields
}

func (w *World) checkFlow(c Card, stored bool) error {
	f := c.Flow
	if f == nil || c.Owner == "" || w.Players[c.Owner] == nil || c.Do != "pos" || c.Amount != 0 || len(c.Uses) > 0 || !reflect.DeepEqual(c.When, Expr{}) || c.Family != f.family(c.Scope) || !validLabel(c.Name) || !validLabel(c.Desc) {
		return errFlow
	}
	if c.Scope != "T2" && c.Scope != "T3" && !(w.Mode == "lab" && c.Scope == "T1") {
		return errAccess
	}
	if f.Params == nil || len(f.Params) > 8 || len(f.Entries) < 1 || len(f.Entries) > 8 {
		return errFlow
	}
	allowed := map[string]bool{}
	for _, field := range w.flowFields(c.Scope, stored) {
		allowed["@"+field] = true
	}
	for _, p := range f.Params {
		if !validFlowName(p.Name) || !inNumberRange(p.Value) || allowed["$"+p.Name] {
			return errParams
		}
		allowed["$"+p.Name] = true
	}
	ports := map[int]bool{}
	remaining := 64
	for _, entry := range f.Entries {
		if entry.Port < 0 || entry.Port > maxPort || ports[entry.Port] || entry.Access != "local" && entry.Access != "team" || entry.Inputs == nil || len(entry.Inputs) > 6 || len(entry.Steps) == 0 {
			return errFlow
		}
		ports[entry.Port] = true
		if entry.Offer != "" && (c.Scope != "T3" || entry.Access != "team" || entry.Offer != "receive" && entry.Offer != "fund") {
			return errAccess
		}
		bound := maps.Clone(allowed)
		for _, name := range entry.Inputs {
			if !validFlowName(name) || bound[name] {
				return errFlow
			}
			bound[name] = true
		}
		if err := w.checkSteps(c.Scope, entry.Steps, bound, 0, &remaining, fmt.Sprintf(":%d / ", entry.Port)); err != nil {
			return err
		}
	}
	return nil
}

func parseAddress(s string) (string, Pos, bool) {
	if s == worldAddress {
		return "T4", Pos{}, true
	}
	m := fixedAddress.FindStringSubmatch(s)
	if m == nil {
		return "", Pos{}, false
	}
	x, _ := strconv.Atoi(m[2])
	y, _ := strconv.Atoi(m[3])
	return m[1], Pos{x, y}, true
}

func (w *World) checkSteps(scope string, steps []FlowStep, bound map[string]bool, depth int, remaining *int, prefix string) error {
	if depth > 5 {
		return errFlow
	}
	for index, s := range steps {
		path := prefix + strconv.Itoa(index+1)
		invalid := func(cause error) error { return fmt.Errorf("%s · %w", path, cause) }
		*remaining--
		if *remaining < 0 || s.Args == nil || len(s.Args) > 6 || s.As != "" && !validFlowName(s.As) {
			return invalid(errFlow)
		}
		for _, a := range s.Args {
			if bound[a] {
				continue
			}
			n, err := strconv.Atoi(a)
			if err != nil || !inNumberRange(n) || strconv.Itoa(n) != a {
				return invalid(errOperand)
			}
		}
		if s.Op != "pos" && (s.To != "" || s.Port != nil) || s.Op != "if" && (s.Then != nil || s.Else != nil || s.Unknown != nil) {
			return invalid(errFlow)
		}
		n := len(s.Args)
		switch s.Op {
		case "return", "reject":
			if index != len(steps)-1 || s.As != "" || n > 1 || s.Op == "reject" && n != 0 {
				return invalid(errFlow)
			}
		case "if":
			if s.As != "" || n != 1 || len(s.Then) == 0 {
				return invalid(errFlow)
			}
			for j, branch := range [][]FlowStep{s.Then, s.Else, s.Unknown} {
				if len(branch) == 0 {
					continue
				}
				label := [...]string{"then", "else", "unknown"}[j]
				if err := w.checkSteps(scope, branch, maps.Clone(bound), depth+1, remaining, path+"."+label+"."); err != nil {
					return err
				}
			}
		case "pos":
			if s.Port == nil || *s.Port < 0 || *s.Port > maxPort {
				return invalid(errFlow)
			}
			if s.To != "LOCAL" && s.To != "OWNER" {
				level, at, ok := parseAddress(s.To)
				if !ok || !w.In(at) {
					return invalid(errFlow)
				}
				if level == "T4" && !validCoreRequest(scope, *s.Port, n) {
					return invalid(errAccess)
				}
			}
		case "set", "not", "known", "denied", "accepted", "failed", "none":
			if n != 1 || s.As == "" {
				return invalid(errFlow)
			}
		case "min", "max", "add", "sub", "eq", "lt", "gt", "le", "ge", "and", "or":
			if n != 2 || s.As == "" {
				return invalid(errFlow)
			}
		default:
			return invalid(errFlow)
		}
		if s.As != "" {
			bound[s.As] = true
		}
	}
	return nil
}

// Both candidate formats share the same registration, charging and loading
// checks. An explicit format marker can never fall back to card-1.
func (w *World) decodeCandidate(e *Entity, raw string) (Card, error) {
	if len(raw) > 8192 {
		return Card{}, errors.New("卡片超出 8192 字节或编码无效")
	}
	var marker struct{ Format json.RawMessage }
	if json.Unmarshal([]byte(raw), &marker) == nil && len(bytes.TrimSpace(marker.Format)) > 0 {
		if !w.supportsFlow(e) {
			return Card{}, errAccess
		}
		return parseFlow(raw, e.Level)
	}
	return parseCandidate(raw, w.cardPermissions(e))
}
