package main

import (
	"bytes"
	"encoding/json"
	"os"
	"reflect"
	"regexp"
	"strings"
	"testing"

	"github.com/freelyfaith/freely/internal/decisions"
)

const constructor = `{"universes":{"S":["a"]},"grants":[{"actor":"agent","role":"contributor","profiles":["P"],"sources":["S"],"human":false}],"artifacts":[]}`
const proposeArgs = `{"proposal":{"ref":"D","profile":"P","source":"S","rule":"r","value":"v","rationale":"x","supersedes":null,"material":false,"author":"agent","relation":null,"relation_target":null}}`

// states returns the digests before and after the single valid proposal.
func states(t *testing.T) (string, string) {
	t.Helper()
	l, err := decisions.NewLedger(map[string][]string{"S": {"a"}},
		[]decisions.Grant{{Actor: "agent", Role: "contributor", Profiles: []string{"P"}, Sources: []string{"S"}}}, nil)
	if err != nil {
		t.Fatal(err)
	}
	before, _ := l.StateDigest()
	if err := l.Propose(decisions.Proposal{Ref: "D", Profile: "P", Source: "S", Rule: "r", Value: "v", Rationale: "x", Author: "agent"}); err != nil {
		t.Fatal(err)
	}
	after, _ := l.StateDigest()
	return before, after
}

func replayTraces(t *testing.T, traces string) (traceReport, error) {
	t.Helper()
	var out bytes.Buffer
	err := traceCheck(strings.NewReader(`{"kind":"synthetic-python-go-trace-v1","traces":[`+traces+`]}`), &out, nil)
	var report traceReport
	if out.Len() > 0 {
		if e := json.Unmarshal(out.Bytes(), &report); e != nil {
			t.Fatal(e)
		}
	}
	return report, err
}

func one(name, state, steps string) string {
	return `{"name":"` + name + `","constructor":` + constructor + `,"state":"` + state + `","steps":[` + steps + `]}`
}

func step(op, args, outcome, state string) string {
	return `{"op":"` + op + `","args":` + args + `,` + outcome + `,"state":"` + state + `"}`
}

func TestTraceCheckMatchesAndDetectsMismatch(t *testing.T) {
	before, after := states(t)
	null, err := decisions.Digest(nil)
	if err != nil {
		t.Fatal(err)
	}
	accepted := step("propose", proposeArgs, `"result":"`+null+`"`, after)
	refusal := step("propose", proposeArgs, `"refusal":"immutable_proposal"`, after)
	report, err := replayTraces(t, one("good", before, accepted+","+refusal))
	if err != nil || !reflect.DeepEqual(report.Passed, []string{"good"}) || report.StepsMatched != 2 {
		t.Fatalf("%+v %v", report, err)
	}
	for name, bad := range map[string]string{
		"initial state":    one("t", after, accepted),
		"result":           one("t", before, step("propose", proposeArgs, `"result":"0"`, after)),
		"refusal code":     one("t", before, accepted+","+step("propose", proposeArgs, `"refusal":"other"`, after)),
		"missing refusal":  one("t", before, step("propose", proposeArgs, `"refusal":"immutable_proposal"`, before)),
		"extra refusal":    one("t", before, accepted+","+step("propose", proposeArgs, `"result":"`+null+`"`, after)),
		"state":            one("t", before, step("propose", proposeArgs, `"result":"`+null+`"`, before)),
		"unknown op":       one("t", before, step("invent", `{}`, `"result":"`+null+`"`, before)),
		"unknown argument": one("t", before, step("observations", `{"question_id":"q","extra":1}`, `"refusal":"unknown_inquiry"`, before)),
		"missing argument": one("t", before, step("observations", `{}`, `"refusal":"unknown_inquiry"`, before)),
		"constructor":      `{"name":"t","constructor":` + constructor + `,"refusal":"invalid_source_universe","steps":[]}`,
	} {
		report, err := replayTraces(t, bad)
		if err == nil || len(report.Failed) != 1 || len(report.Passed) != 0 {
			t.Errorf("%s not detected: %+v %v", name, report, err)
		}
	}
}

func TestTraceCheckFailsOnAnyStepItCannotCompare(t *testing.T) {
	before, after := states(t)
	null, _ := decisions.Digest(nil)
	accepted := step("propose", proposeArgs, `"result":"`+null+`"`, after)
	unported := step("invented_operation", `{}`, `"result":"0"`, "0")
	wrong := step("propose", proposeArgs, `"refusal":"would fail if replayed"`, "0")
	report, err := replayTraces(t, one("cut", before, accepted+","+unported+","+wrong)+","+one("whole", before, accepted))
	if err == nil || !reflect.DeepEqual(report.Failed, []string{"cut"}) ||
		!reflect.DeepEqual(report.Passed, []string{"whole"}) || report.StepsMatched != 2 || report.StepsSkipped != 2 {
		t.Fatalf("%+v %v", report, err)
	}
}

func TestTraceCheckRejectsEmptyOrAmbiguousSuites(t *testing.T) {
	before, _ := states(t)
	for _, traces := range []string{"", one("a", before, "") + "," + one("a", before, ""), one("", before, "")} {
		if _, err := replayTraces(t, traces); err == nil {
			t.Errorf("accepted %q", traces)
		}
	}
}

// referenceOperations reads the reference Ledger's public methods from source.
func referenceOperations(t *testing.T) []string {
	t.Helper()
	raw, err := os.ReadFile("../../prototype/decision_lifecycle.py")
	if err != nil {
		t.Fatal(err)
	}
	_, class, found := strings.Cut(string(raw), "\nclass Ledger:")
	class, _, ended := strings.Cut(class, "\ndef replay_frozen(")
	if !found || !ended {
		t.Fatal("cannot locate the reference Ledger class")
	}
	ops := []string{}
	for _, m := range regexp.MustCompile(`\n    def ([a-z]\w*)\(self`).FindAllStringSubmatch(class, -1) {
		if m[1] != "index" { // a property, not a recorded call
			ops = append(ops, m[1])
		}
	}
	return ops
}

// Every public reference operation must be replayed; none may be deferred.
func TestEveryReferenceOperationIsPorted(t *testing.T) {
	operations := referenceOperations(t)
	if len(operations) != 26 {
		t.Fatalf("reference operations changed: %v", operations)
	}
	for _, op := range operations {
		if invoke, _ := call(nil, op, json.RawMessage(`{}`)); invoke == nil {
			t.Errorf("unported operation %s", op)
		}
	}
}

func TestReplayCommandRefusesWithTheStableCode(t *testing.T) {
	var out bytes.Buffer
	err := command([]string{"replay"})
	if err == nil || !strings.HasPrefix(err.Error(), "usage:") {
		t.Fatal(err)
	}
	if err := replay(strings.NewReader("{"), &out, "0"); err == nil ||
		err.Error() != "invalid_or_missing_frozen_dependency" || out.Len() != 0 {
		t.Fatal(err, out.String())
	}
}
