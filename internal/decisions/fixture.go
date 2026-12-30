// Package decisions is the single synthetic authority and effectivity contract:
// the in-memory lifecycle Ledger and, in this file, the earlier read-only fixture
// evaluator. It does not authenticate actors, approve renderings, or release
// Scripture, and a fixture adoption is not real authority.
package decisions

import (
	"bytes"
	"crypto/sha256"
	"encoding/hex"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"sort"
	"strings"
)

const (
	Mechanical  = 1
	Targeted    = 2
	Full        = 3
	FixtureKind = "synthetic-decision-conformance-v1"
)

type Proposal struct {
	Ref            string  `json:"ref"`
	Profile        string  `json:"profile"`
	Source         string  `json:"source"`
	Rule           string  `json:"rule"`
	Value          string  `json:"value"`
	Rationale      string  `json:"rationale"`
	Supersedes     *string `json:"supersedes"`
	Material       bool    `json:"material"`
	Author         string  `json:"author"`
	Relation       *string `json:"relation"`
	RelationTarget *string `json:"relation_target"`
}

type Scope struct {
	Proposal       string   `json:"proposal"`
	Profile        string   `json:"profile"`
	Source         string   `json:"source"`
	Included       []string `json:"included"`
	Excluded       []string `json:"excluded"`
	Unresolved     []string `json:"unresolved"`
	Reviewer       string   `json:"reviewer"`
	ProposalDigest string   `json:"proposal_digest"`
	SourceDigest   string   `json:"source_digest"`
	Replaces       *string  `json:"replaces"`
}

type Snapshot struct {
	Active       [][2]string `json:"active"`
	SourceDigest string      `json:"source_digest"`
	Blockers     []string    `json:"blockers"`
	Predecessor  *string     `json:"predecessor"`
	Disposition  []string    `json:"disposition"`
}

type Finding struct {
	Target         string   `json:"target"`
	ProposalDigest string   `json:"proposal_digest"`
	Profile        string   `json:"profile"`
	Source         string   `json:"source"`
	Occurrences    []string `json:"occurrences"`
	Reviewer       string   `json:"reviewer"`
	Reason         string   `json:"reason"`
}

type Artifact struct {
	ID          string   `json:"id"`
	Profile     string   `json:"profile"`
	Source      string   `json:"source"`
	Occurrences []string `json:"occurrences"`
}

// Fixture is exported from the Python reference. Active records are a synthetic
// input, not proof of an authenticated event chain or of qualified human authority.
type Fixture struct {
	Kind             string              `json:"kind"`
	Universes        map[string][]string `json:"universes"`
	Profiles         []string            `json:"profiles"`
	ProfileSources   [][2]string         `json:"profile_sources"`
	Head             string              `json:"head"`
	Snapshot         Snapshot            `json:"snapshot"`
	Proposals        map[string]Proposal `json:"proposals"`
	States           map[string]string   `json:"states"`
	Scopes           map[string]Scope    `json:"scopes"`
	ScopeHeads       map[string][]string `json:"scope_heads"`
	PriorMateriality []string            `json:"prior_materiality_proposals"`
	Settled          []string            `json:"settled_scope_proposals"`
	Findings         map[string]Finding  `json:"findings"`
	Artifacts        []Artifact          `json:"artifacts"`
}

type Request struct {
	Operation    string `json:"operation"`
	ExpectedHead string `json:"expected_head"`
	Profile      string `json:"profile,omitempty"`
	Source       string `json:"source,omitempty"`
	Occurrence   string `json:"occurrence,omitempty"`
	Rule         string `json:"rule,omitempty"`
	Proposal     string `json:"proposal,omitempty"`
	Scope        string `json:"scope,omitempty"`
}

type Decision struct {
	Ref            string `json:"ref"`
	ProposalDigest string `json:"proposal_digest"`
	ScopeDigest    string `json:"scope_digest"`
	Rule           string `json:"rule"`
	Value          string `json:"value"`
}

type Assignment struct {
	Status     string     `json:"status"`
	Governance string     `json:"governance"`
	Profile    string     `json:"profile"`
	Source     string     `json:"source"`
	Occurrence string     `json:"occurrence"`
	Decisions  []Decision `json:"decisions"`
}

type Delta struct {
	Occurrence string   `json:"occurrence"`
	Old        []string `json:"old"`
	New        []string `json:"new"`
}

type Affected struct {
	ID          string `json:"id"`
	MinimumTier int    `json:"minimum_tier"`
}

type Impact struct {
	Kind      string     `json:"kind"`
	Base      string     `json:"base"`
	Successor string     `json:"successor"`
	Delta     []Delta    `json:"delta"`
	Affected  []Affected `json:"affected"`
}

func refuse(code string) error { return errors.New(code) }

// Digest reproduces the reference's sorted-key, compact JSON digest for the
// restricted ASCII fixture schema. It is not a general canonical JSON standard.
// Unicode/float interchange is deliberately deferred to a separately specified contract.
func Digest(v any) (string, error) {
	raw, err := json.Marshal(v)
	if err != nil {
		return "", err
	}
	var normalized any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if err := d.Decode(&normalized); err != nil {
		return "", err
	}
	if !fixtureValue(normalized) {
		return "", refuse("unsupported_fixture_encoding")
	}
	var buf bytes.Buffer
	e := json.NewEncoder(&buf)
	e.SetEscapeHTML(false)
	if err := e.Encode(normalized); err != nil {
		return "", err
	}
	sum := sha256.Sum256(bytes.TrimSuffix(buf.Bytes(), []byte("\n")))
	return hex.EncodeToString(sum[:]), nil
}

func fixtureValue(v any) bool {
	switch x := v.(type) {
	case string:
		for _, r := range x {
			if r > 127 {
				return false
			}
		}
	case map[string]any:
		for k, w := range x {
			if !fixtureValue(k) || !fixtureValue(w) {
				return false
			}
		}
	case []any:
		for _, w := range x {
			if !fixtureValue(w) {
				return false
			}
		}
	case json.Number:
		return !strings.ContainsAny(string(x), ".eE")
	}
	return true
}

func matches(v any, want string) bool { got, err := Digest(v); return err == nil && got == want }
func contains(xs []string, x string) bool {
	for _, v := range xs {
		if v == x {
			return true
		}
	}
	return false
}
func knownPair(f Fixture, p, s string) bool {
	for _, pair := range f.ProfileSources {
		if pair == [2]string{p, s} {
			return true
		}
	}
	return false
}
func unique(xs []string) bool {
	seen := map[string]bool{}
	for _, x := range xs {
		if x == "" || seen[x] {
			return false
		}
		seen[x] = true
	}
	return true
}
func sortedUnique(xs []string) bool { return unique(xs) && sort.StringsAreSorted(xs) }
func sameRefs(a, b []string) bool {
	if len(a) != len(b) {
		return false
	}
	for i := range a {
		if a[i] != b[i] {
			return false
		}
	}
	return true
}
func partition(ids []string, parts ...[]string) bool {
	seen := map[string]bool{}
	allowed := map[string]bool{}
	for _, id := range ids {
		allowed[id] = true
	}
	for _, part := range parts {
		if !sortedUnique(part) {
			return false
		}
		for _, id := range part {
			if seen[id] || !allowed[id] {
				return false
			}
			seen[id] = true
		}
	}
	return len(seen) == len(ids)
}

func (f Fixture) policy(ref, scopeID string) (Proposal, Scope, error) {
	p, ok := f.Proposals[ref]
	if !ok || p.Ref != ref || !knownPair(f, p.Profile, p.Source) || strings.TrimSpace(p.Rule) == "" || strings.TrimSpace(p.Value) == "" {
		return p, Scope{}, refuse("invalid_proposal")
	}
	if p.Relation != nil || p.RelationTarget != nil {
		return p, Scope{}, refuse("unsupported_relation")
	}
	s, ok := f.Scopes[scopeID]
	if !ok || s.Proposal != ref || s.Profile != p.Profile || s.Source != p.Source {
		return p, s, refuse("scope_proposal_mismatch")
	}
	if !matches(s, scopeID) || !matches(p, s.ProposalDigest) || s.SourceDigest != f.Snapshot.SourceDigest {
		return p, s, refuse("invalid_scope_digest")
	}
	if !partition(f.Universes[p.Source], s.Included, s.Excluded, s.Unresolved) {
		return p, s, refuse("incomplete_or_overlapping_scope")
	}
	return p, s, nil
}

// validate validates the supported read-only fixture envelope, not real authority.
// Expected head is checked separately before evaluating current work.
func (f Fixture) validate() error {
	if f.Kind != FixtureKind {
		return refuse("unsupported_fixture_kind")
	}
	if f.PriorMateriality == nil || f.Settled == nil || f.ScopeHeads == nil || f.States == nil {
		return refuse("incomplete_fixture_history")
	}
	if len(f.Universes) == 0 || !unique(f.Profiles) || !matches(f.Universes, f.Snapshot.SourceDigest) || !matches(f.Snapshot, f.Head) {
		return refuse("invalid_snapshot_digest")
	}
	for source, ids := range f.Universes {
		if source == "" || len(ids) == 0 || !sortedUnique(ids) {
			return refuse("invalid_source_universe")
		}
	}
	pairs := map[[2]string]bool{}
	for _, pair := range f.ProfileSources {
		if pairs[pair] || !contains(f.Profiles, pair[0]) || len(f.Universes[pair[1]]) == 0 {
			return refuse("unknown_profile_source")
		}
		pairs[pair] = true
	}
	seen := map[string]bool{}
	for _, active := range f.Snapshot.Active {
		if seen[active[0]] || f.States[active[0]] != "adopted" {
			return refuse("invalid_effective_selection")
		}
		seen[active[0]] = true
		if _, _, err := f.policy(active[0], active[1]); err != nil {
			return err
		}
	}
	if !unique(f.Snapshot.Blockers) {
		return refuse("invalid_blocking_finding")
	}
	for _, id := range f.Snapshot.Blockers {
		finding, ok := f.Findings[id]
		p, pok := f.Proposals[finding.Target]
		if !ok || !pok || !matches(finding, id) || !matches(p, finding.ProposalDigest) || p.Profile != finding.Profile || p.Source != finding.Source || !knownPair(f, finding.Profile, finding.Source) || len(finding.Occurrences) == 0 || !unique(finding.Occurrences) {
			return refuse("invalid_blocking_finding")
		}
		for _, o := range finding.Occurrences {
			if !contains(f.Universes[finding.Source], o) {
				return refuse("invalid_blocking_finding")
			}
		}
	}
	ids := map[string]bool{}
	for _, a := range f.Artifacts {
		if a.ID == "" || ids[a.ID] || !knownPair(f, a.Profile, a.Source) || len(a.Occurrences) == 0 || !unique(a.Occurrences) {
			return refuse("invalid_artifact_scope")
		}
		for _, o := range a.Occurrences {
			if !contains(f.Universes[a.Source], o) {
				return refuse("invalid_artifact_scope")
			}
		}
		ids[a.ID] = true
	}
	return nil
}

func (f Fixture) resolve(snap Snapshot, profile, source, occurrence, rule string, ignoreBlockers bool) ([]Decision, error) {
	if !contains(f.Profiles, profile) {
		return nil, refuse("unknown_profile")
	}
	if !contains(f.Universes[source], occurrence) {
		return nil, refuse("unknown_occurrence")
	}
	if !knownPair(f, profile, source) {
		return nil, refuse("unknown_profile_source")
	}
	if !ignoreBlockers {
		for _, id := range snap.Blockers {
			finding := f.Findings[id]
			if finding.Profile == profile && finding.Source == source && contains(finding.Occurrences, occurrence) {
				return nil, refuse("blocking_finding")
			}
		}
	}
	result := make([]Decision, 0)
	rules := map[string]bool{}
	for _, binding := range snap.Active {
		p, s, err := f.policy(binding[0], binding[1])
		if err != nil {
			return nil, err
		}
		if p.Profile != profile || p.Source != source || (rule != "" && p.Rule != rule) {
			continue
		}
		if contains(s.Unresolved, occurrence) {
			return nil, refuse("unresolved_scope")
		}
		if contains(s.Included, occurrence) {
			if rules[p.Rule] {
				return nil, refuse("conflicting_policy")
			}
			rules[p.Rule] = true
			result = append(result, Decision{p.Ref, s.ProposalDigest, binding[1], p.Rule, p.Value})
		}
	}
	sort.Slice(result, func(i, j int) bool { return result[i].Rule < result[j].Rule })
	return result, nil
}

func (f Fixture) check(req Request) error {
	if req.ExpectedHead != f.Head {
		return refuse("stale_governance")
	}
	return f.validate()
}

func (f Fixture) Resolve(req Request) (Assignment, error) {
	if err := f.check(req); err != nil {
		return Assignment{}, err
	}
	d, err := f.resolve(f.Snapshot, req.Profile, req.Source, req.Occurrence, req.Rule, false)
	if err != nil {
		return Assignment{}, err
	}
	status := "resolved"
	if len(d) == 0 {
		status = "no_applicable_policy"
	}
	return Assignment{status, f.Head, req.Profile, req.Source, req.Occurrence, d}, nil
}

func refs(ds []Decision) []string {
	r := make([]string, 0, len(ds))
	for _, d := range ds {
		r = append(r, d.Ref)
	}
	return r
}
func minimum(old, new []Decision, material bool) int {
	if material || len(old) != len(new) {
		return Full
	}
	t := Mechanical
	for i, d := range old {
		if d.Rule != new[i].Rule {
			return Full
		}
		if d.Value != new[i].Value {
			t = Targeted
		}
	}
	return t
}

// lineageHistory reports settled scope on the rule key, or anything an
// unadopted proposal on it leaves behind. This slice implements neither
// inheritance nor distinctness, so it refuses rather than ignore them.
func (f Fixture) lineageHistory(p Proposal) bool {
	for ref, q := range f.Proposals {
		if q.Profile != p.Profile || q.Source != p.Source || q.Rule != p.Rule {
			continue
		}
		if contains(f.Settled, ref) {
			return true
		}
		state := f.States[ref]
		if ref == p.Ref || (state != "proposed" && state != "deferred" && state != "rejected") {
			continue
		}
		if q.Material || contains(f.PriorMateriality, ref) || len(f.ScopeHeads[ref]) > 1 {
			return true
		}
		for _, head := range f.ScopeHeads[ref] {
			if len(f.Scopes[head].Unresolved) > 0 {
				return true
			}
		}
	}
	return false
}

// Preview computes the minimum structural tier only for a single prospective
// transition with no prior materiality history. It is NOT an adoption-ready
// ImpactPlan, and does not implement inherited escalation or requalification.
func (f Fixture) Preview(req Request) (Impact, error) {
	if err := f.check(req); err != nil {
		return Impact{}, err
	}
	if len(f.Snapshot.Blockers) > 0 {
		return Impact{}, refuse("unsupported_blocked_preview")
	}
	p, ok := f.Proposals[req.Proposal]
	if !ok {
		return Impact{}, refuse("unknown_proposal")
	}
	if f.States[p.Ref] != "proposed" && f.States[p.Ref] != "deferred" {
		return Impact{}, refuse("not_proposed")
	}
	if contains(f.PriorMateriality, p.Ref) {
		return Impact{}, refuse("unsupported_materiality_history")
	}
	p, s, err := f.policy(req.Proposal, req.Scope)
	if err != nil {
		return Impact{}, err
	}
	if f.lineageHistory(p) {
		return Impact{}, refuse("unsupported_lineage_history")
	}
	heads := f.ScopeHeads[p.Ref]
	if len(heads) > 1 {
		return Impact{}, refuse("conflicting_scope")
	}
	if len(heads) != 1 || heads[0] != req.Scope {
		return Impact{}, refuse("stale_scope")
	}
	if len(s.Unresolved) > 0 {
		return Impact{}, refuse("unresolved_scope")
	}
	active := make([][2]string, 0, len(f.Snapshot.Active)+1)
	found := false
	for _, a := range f.Snapshot.Active {
		if p.Supersedes != nil && a[0] == *p.Supersedes {
			old := f.Proposals[a[0]]
			if old.Profile != p.Profile || old.Source != p.Source || old.Rule != p.Rule {
				return Impact{}, refuse("invalid_supersession")
			}
			found = true
			continue
		}
		active = append(active, a)
	}
	if p.Supersedes != nil && !found {
		return Impact{}, refuse("invalid_supersession")
	}
	active = append(active, [2]string{p.Ref, req.Scope})
	sort.Slice(active, func(i, j int) bool { return active[i][0] < active[j][0] })
	after := Snapshot{Active: active, SourceDigest: f.Snapshot.SourceDigest, Blockers: []string{}, Predecessor: &f.Head, Disposition: []string{}}
	successor, err := Digest(after)
	if err != nil {
		return Impact{}, err
	}
	result := Impact{Kind: "synthetic_minimum_impact_only", Base: f.Head, Successor: successor, Delta: []Delta{}, Affected: []Affected{}}
	tiers := map[string]int{}
	for _, o := range f.Universes[p.Source] {
		old, err := f.resolve(f.Snapshot, p.Profile, p.Source, o, "", true)
		if err != nil {
			return Impact{}, err
		}
		new, err := f.resolve(after, p.Profile, p.Source, o, "", true)
		if err != nil {
			return Impact{}, err
		}
		if sameRefs(refs(old), refs(new)) {
			continue
		}
		result.Delta = append(result.Delta, Delta{o, refs(old), refs(new)})
		tiers[o] = minimum(old, new, p.Material)
	}
	covered := map[string]bool{}
	for _, a := range f.Artifacts {
		if a.Profile != p.Profile || a.Source != p.Source {
			continue
		}
		t := 0
		for _, o := range a.Occurrences {
			if tier, ok := tiers[o]; ok {
				covered[o] = true
				if tier > t {
					t = tier
				}
			}
		}
		if t > 0 {
			result.Affected = append(result.Affected, Affected{a.ID, t})
		}
	}
	if len(covered) != len(tiers) {
		return Impact{}, refuse("incomplete_artifact_index")
	}
	sort.Slice(result.Affected, func(i, j int) bool { return result.Affected[i].ID < result.Affected[j].ID })
	return result, nil
}

func (f Fixture) Run(req Request) (any, error) {
	switch req.Operation {
	case "resolve":
		return f.Resolve(req)
	case "preview":
		return f.Preview(req)
	default:
		return nil, refuse("unsupported_operation")
	}
}

// Decode rejects unknown input fields and trailing documents for this fixture-only tool.
func Decode(r io.Reader, v any) error {
	d := json.NewDecoder(r)
	d.DisallowUnknownFields()
	if err := d.Decode(v); err != nil {
		return fmt.Errorf("invalid fixture JSON: %w", err)
	}
	var extra any
	if err := d.Decode(&extra); err != io.EOF {
		return refuse("trailing_fixture_json")
	}
	return nil
}
