package main

import (
	"bytes"
	"encoding/json"
	"fmt"
	"io"
	"maps"
	"os"
	"reflect"
	"slices"
	"strings"

	"github.com/freelyfaith/freely/internal/decisions"
)

// trace-check replays Python Ledger traces (prototype/go_trace_conformance.py)
// against the Go ledger. It is synthetic conformance evidence, not authorization.

const traceKind = "synthetic-python-go-trace-v1"

type traceStep struct {
	Op      string          `json:"op"`
	Args    json.RawMessage `json:"args"`
	Refusal string          `json:"refusal,omitempty"`
	Result  string          `json:"result,omitempty"`
	State   string          `json:"state"`
}

type trace struct {
	Name        string `json:"name"`
	Constructor struct {
		Universes map[string][]string  `json:"universes"`
		Grants    []decisions.Grant    `json:"grants"`
		Artifacts []decisions.Artifact `json:"artifacts"`
	} `json:"constructor"`
	Refusal string      `json:"refusal,omitempty"`
	State   string      `json:"state,omitempty"`
	Steps   []traceStep `json:"steps"`
}

type traceSuite struct {
	Kind   string  `json:"kind"`
	Traces []trace `json:"traces"`
}

// traceReport counts every reference step. A step that is not compared is a
// failure: no operation is deferred.
type traceReport struct {
	Kind         string   `json:"kind"`
	Traces       int      `json:"traces"`
	Passed       []string `json:"passed"`
	Failed       []string `json:"failed"`
	StepsMatched int      `json:"steps_matched"`
	StepsSkipped int      `json:"steps_skipped"`
	PassedCount  int      `json:"passed_count"`
}

// released is one manifest compiled during replay, with the Go-exported bundle.
type released struct {
	Manifest string `json:"manifest"`
	Bundle   string `json:"bundle"`
}

// decode requires exactly the fields of v: no unknown and no omitted argument.
func decode(raw json.RawMessage, v any) error {
	var given map[string]json.RawMessage
	if err := json.Unmarshal(raw, &given); err != nil {
		return err
	}
	t := reflect.TypeOf(v).Elem()
	for i := range t.NumField() {
		name, _, _ := strings.Cut(t.Field(i).Tag.Get("json"), ",")
		if _, ok := given[name]; !ok {
			return fmt.Errorf("missing argument %q", name)
		}
	}
	d := json.NewDecoder(bytes.NewReader(raw))
	d.DisallowUnknownFields()
	return d.Decode(v)
}

// call decodes the arguments for one operation and returns its invocation.
func call(l *decisions.Ledger, op string, raw json.RawMessage) (func() (any, error), error) {
	switch op {
	case "register_artifact":
		var a struct {
			Artifact decisions.Artifact `json:"artifact"`
		}
		return func() (any, error) { return nil, l.RegisterArtifact(a.Artifact) }, decode(raw, &a)
	case "propose":
		var a struct {
			Proposal decisions.Proposal `json:"proposal"`
		}
		return func() (any, error) { return nil, l.Propose(a.Proposal) }, decode(raw, &a)
	case "dispose":
		var a struct {
			Ref    string `json:"ref"`
			Actor  string `json:"actor"`
			State  string `json:"state"`
			Reason string `json:"reason"`
		}
		return func() (any, error) { return nil, l.Dispose(a.Ref, a.Actor, a.State, a.Reason) }, decode(raw, &a)
	case "confirm_scope":
		var a struct {
			Ref        string   `json:"ref"`
			Included   []string `json:"included"`
			Excluded   []string `json:"excluded"`
			Unresolved []string `json:"unresolved"`
			Reviewer   string   `json:"reviewer"`
			Replaces   *string  `json:"replaces"`
		}
		return func() (any, error) {
			return l.ConfirmScope(a.Ref, a.Included, a.Excluded, a.Unresolved, a.Reviewer, a.Replaces)
		}, decode(raw, &a)
	case "adjudicate_scope":
		var a struct {
			Ref      string   `json:"ref"`
			Selected string   `json:"selected"`
			Expected []string `json:"expected"`
			Reviewer string   `json:"reviewer"`
			Reason   string   `json:"reason"`
		}
		return func() (any, error) {
			return l.AdjudicateScope(a.Ref, a.Selected, a.Expected, a.Reviewer, a.Reason)
		}, decode(raw, &a)
	case "determine_distinct":
		var a struct {
			Ref      string `json:"ref"`
			Prior    string `json:"prior"`
			Reviewer string `json:"reviewer"`
			Reason   string `json:"reason"`
		}
		return func() (any, error) { return l.DetermineDistinct(a.Ref, a.Prior, a.Reviewer, a.Reason) }, decode(raw, &a)
	case "reopen_scope_settlement":
		var a struct {
			Settlement string `json:"settlement"`
			Steward    string `json:"steward"`
			Reviewer   string `json:"reviewer"`
			Reason     string `json:"reason"`
		}
		return func() (any, error) {
			return nil, l.ReopenScopeSettlement(a.Settlement, a.Steward, a.Reviewer, a.Reason)
		}, decode(raw, &a)
	case "scope_settlements":
		var a struct {
			Ref string `json:"ref"`
		}
		return func() (any, error) { return l.ScopeSettlements(a.Ref) }, decode(raw, &a)
	case "resolve":
		var a struct {
			Snapshot   string  `json:"snapshot"`
			Profile    string  `json:"profile"`
			Source     string  `json:"source"`
			Occurrence string  `json:"occurrence"`
			Rule       *string `json:"rule"`
		}
		return func() (any, error) {
			return l.Resolve(a.Snapshot, a.Profile, a.Source, a.Occurrence, optional(a.Rule))
		}, decode(raw, &a)
	case "resolve_current", "assignment":
		var a struct {
			Expected   string  `json:"expected"`
			Profile    string  `json:"profile"`
			Source     string  `json:"source"`
			Occurrence string  `json:"occurrence"`
			Rule       *string `json:"rule"`
		}
		return func() (any, error) {
			if op == "assignment" {
				return l.Assignment(a.Expected, a.Profile, a.Source, a.Occurrence, optional(a.Rule))
			}
			return l.ResolveCurrent(a.Expected, a.Profile, a.Source, a.Occurrence, optional(a.Rule))
		}, decode(raw, &a)
	case "preview_impact":
		var a struct {
			Ref          string `json:"ref"`
			ScopeID      string `json:"scope_id"`
			ExpectedHead string `json:"expected_head"`
			Record       bool   `json:"record"`
		}
		return func() (any, error) { return l.PreviewImpact(a.Ref, a.ScopeID, a.ExpectedHead, a.Record) }, decode(raw, &a)
	case "impact_report":
		var a struct {
			PlanID        string  `json:"plan_id"`
			MaterialityID *string `json:"materiality_id"`
		}
		return func() (any, error) { return l.ImpactReport(a.PlanID, optional(a.MaterialityID)) }, decode(raw, &a)
	case "confirm_materiality":
		var a struct {
			PlanID   string         `json:"plan_id"`
			Reviewer string         `json:"reviewer"`
			Tiers    map[string]int `json:"tiers"`
			Replaces *string        `json:"replaces"`
		}
		return func() (any, error) {
			return l.ConfirmMateriality(a.PlanID, a.Reviewer, a.Tiers, a.Replaces)
		}, decode(raw, &a)
	case "adjudicate_materiality":
		var a struct {
			PlanID   string         `json:"plan_id"`
			Selected *string        `json:"selected"`
			Expected []string       `json:"expected"`
			Reviewer string         `json:"reviewer"`
			Reason   string         `json:"reason"`
			Tiers    map[string]int `json:"tiers"`
		}
		return func() (any, error) {
			return l.AdjudicateMaterialityAt(a.PlanID, a.Selected, a.Expected, a.Tiers, a.Reviewer, a.Reason)
		}, decode(raw, &a)
	case "adopt":
		var a struct {
			PlanID        string  `json:"plan_id"`
			MaterialityID string  `json:"materiality_id"`
			Steward       string  `json:"steward"`
			Expected      string  `json:"expected"`
			Inquiry       *string `json:"inquiry"`
		}
		return func() (any, error) {
			return l.Adopt(a.PlanID, a.MaterialityID, a.Steward, a.Expected, optional(a.Inquiry))
		}, decode(raw, &a)
	case "request":
		var a struct {
			QuestionID string `json:"question_id"`
			Ref        string `json:"ref"`
			Reason     string `json:"reason"`
			Actor      string `json:"actor"`
		}
		return func() (any, error) { return l.Request(a.QuestionID, a.Ref, a.Reason, a.Actor) }, decode(raw, &a)
	case "observations":
		var a struct {
			QuestionID string `json:"question_id"`
		}
		return func() (any, error) { return l.Observations(a.QuestionID) }, decode(raw, &a)
	case "consider":
		var a struct {
			QuestionID     string  `json:"question_id"`
			Actor          string  `json:"actor"`
			Decision       string  `json:"decision"`
			Reason         string  `json:"reason"`
			SourceReviewer *string `json:"source_reviewer"`
		}
		return func() (any, error) {
			return nil, l.Consider(a.QuestionID, a.Actor, a.Decision, a.Reason, a.SourceReviewer)
		}, decode(raw, &a)
	case "report_block":
		var a struct {
			Ref         string   `json:"ref"`
			Occurrences []string `json:"occurrences"`
			Reviewer    string   `json:"reviewer"`
			Reason      string   `json:"reason"`
			Expected    string   `json:"expected"`
		}
		return func() (any, error) {
			return l.ReportBlock(a.Ref, a.Occurrences, a.Reviewer, a.Reason, a.Expected)
		}, decode(raw, &a)
	case "resolve_block":
		var a struct {
			FindingID   string `json:"finding_id"`
			Steward     string `json:"steward"`
			Reviewer    string `json:"reviewer"`
			Reason      string `json:"reason"`
			Expected    string `json:"expected"`
			Disposition string `json:"disposition"`
		}
		return func() (any, error) {
			return nil, l.ResolveBlock(a.FindingID, a.Steward, a.Reviewer, a.Reason, a.Expected, a.Disposition)
		}, decode(raw, &a)
	case "qualify":
		var a struct {
			ArtifactID  string  `json:"artifact_id"`
			Content     string  `json:"content"`
			Reviewer    string  `json:"reviewer"`
			Expected    string  `json:"expected"`
			Tier        int     `json:"tier"`
			Prior       *string `json:"prior"`
			Disposition string  `json:"disposition"`
			Reason      string  `json:"reason"`
		}
		return func() (any, error) {
			return l.Qualify(a.ArtifactID, a.Content, a.Reviewer, a.Expected, a.Tier, a.Prior, a.Disposition, a.Reason)
		}, decode(raw, &a)
	case "authorize_partial":
		var a struct {
			Expected string   `json:"expected"`
			Profile  string   `json:"profile"`
			Source   string   `json:"source"`
			Declared []string `json:"declared"`
			Steward  string   `json:"steward"`
			Reason   string   `json:"reason"`
		}
		return func() (any, error) {
			return l.AuthorizePartial(a.Expected, a.Profile, a.Source, a.Declared, a.Steward, a.Reason)
		}, decode(raw, &a)
	case "compile_candidate":
		var a struct {
			Expected      string   `json:"expected"`
			Profile       string   `json:"profile"`
			Source        string   `json:"source"`
			Declared      []string `json:"declared"`
			ReviewRefs    []string `json:"review_refs"`
			Custodian     string   `json:"custodian"`
			PartialReason *string  `json:"partial_reason"`
			PartialScope  *string  `json:"partial_scope"`
		}
		return func() (any, error) {
			return l.CompileCandidate(a.Expected, a.Profile, a.Source, a.Declared, a.ReviewRefs, a.Custodian,
				a.PartialReason, a.PartialScope)
		}, decode(raw, &a)
	case "export_release", "replay":
		var a struct {
			ManifestID string `json:"manifest_id"`
		}
		return func() (any, error) {
			// The reference returns bytes, recorded as their text.
			read := l.ExportRelease
			if op == "replay" {
				read = l.Replay
			}
			out, err := read(a.ManifestID)
			return string(out), err
		}, decode(raw, &a)
	}
	return nil, fmt.Errorf("unknown operation %q", op)
}

func optional(p *string) string {
	if p == nil {
		return ""
	}
	return *p
}

func code(err error) string {
	if err == nil {
		return ""
	}
	return err.Error()
}

// replayTrace checks one ledger's life. It returns the number of matched steps,
// the releases it compiled and the first mismatch.
func replayTrace(t trace) (int, []released, error) {
	c := t.Constructor
	l, err := decisions.NewLedger(c.Universes, c.Grants, c.Artifacts)
	if code(err) != t.Refusal {
		return 0, nil, fmt.Errorf("constructor: refusal %q, reference %q", code(err), t.Refusal)
	}
	if err != nil {
		if len(t.Steps) != 0 {
			return 0, nil, fmt.Errorf("steps after refused constructor")
		}
		return 0, nil, nil
	}
	if state, err := l.StateDigest(); err != nil || state != t.State {
		return 0, nil, fmt.Errorf("constructor: state differs (%v)", err)
	}
	releases := []released{}
	for i, s := range t.Steps {
		invoke, err := call(l, s.Op, s.Args)
		if err != nil {
			return i, releases, fmt.Errorf("step %d %s: %w", i, s.Op, err)
		}
		result, err := invoke()
		if code(err) != s.Refusal {
			return i, releases, fmt.Errorf("step %d %s: refusal %q, reference %q", i, s.Op, code(err), s.Refusal)
		}
		if err == nil {
			got, err := decisions.Digest(result)
			if err != nil || got != s.Result {
				return i, releases, fmt.Errorf("step %d %s: result differs (%v)", i, s.Op, err)
			}
		}
		if state, err := l.StateDigest(); err != nil || state != s.State {
			return i, releases, fmt.Errorf("step %d %s: state differs (%v)", i, s.Op, err)
		}
		if manifest, ok := result.(string); ok && err == nil && s.Op == "compile_candidate" {
			frozen, err := l.ExportRelease(manifest)
			if err != nil {
				return i, releases, err
			}
			releases = append(releases, released{manifest, string(frozen)})
		}
	}
	return len(t.Steps), releases, nil
}

// traceCheck replays a suite. When bundles is not nil it also receives the
// distinct releases the Go ledger exported, for Python to replay.
func traceCheck(r io.Reader, w, bundles io.Writer) error {
	var s traceSuite
	if err := decisions.Decode(r, &s); err != nil {
		return err
	}
	if s.Kind != traceKind || len(s.Traces) == 0 {
		return fmt.Errorf("invalid trace suite")
	}
	report := traceReport{Kind: "synthetic_conformance_only", Traces: len(s.Traces),
		Passed: []string{}, Failed: []string{}}
	seen, releases := map[string]bool{}, map[string]released{}
	for _, t := range s.Traces {
		if t.Name == "" || seen[t.Name] {
			return fmt.Errorf("invalid or repeated trace name %q", t.Name)
		}
		seen[t.Name] = true
		matched, compiled, err := replayTrace(t)
		report.StepsMatched += matched
		report.StepsSkipped += len(t.Steps) - matched
		if err != nil {
			report.Failed = append(report.Failed, t.Name)
			fmt.Fprintf(os.Stderr, "mismatch %s: %v\n", t.Name, err)
		} else {
			report.Passed = append(report.Passed, t.Name)
		}
		for _, r := range compiled {
			releases[r.Manifest+r.Bundle] = r
		}
	}
	report.PassedCount = len(report.Passed)
	if err := write(w, report); err != nil {
		return err
	}
	if len(report.Failed) > 0 || report.StepsSkipped > 0 {
		return fmt.Errorf("trace conformance mismatch in %d traces, %d steps not compared",
			len(report.Failed), report.StepsSkipped)
	}
	if bundles == nil {
		return nil
	}
	out := []released{}
	for _, k := range slices.Sorted(maps.Keys(releases)) {
		out = append(out, releases[k])
	}
	return write(bundles, out)
}
