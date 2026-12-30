package decisions

import (
	"slices"
	"sort"
	"strings"
	"unicode"
)

// Grant is a fixture appointment. It is not authentication.
type Grant struct {
	Actor    string   `json:"actor"`
	Role     string   `json:"role"`
	Profiles []string `json:"profiles"`
	Sources  []string `json:"sources"`
	Human    bool     `json:"human"`
}

// Ledger is the in-memory synthetic lifecycle ledger ported from the Python
// reference. It is the one authority/effectivity contract: consumers call it
// and never re-implement resolution or grant checks. Every refused call leaves
// it unchanged. Returned values do not alias its state. It has no persistence,
// authenticated identity or concurrency control and is not safe for concurrent
// use; fixture success is not production authority.
//
// Records are immutable once stored. Unlike the reference, every string that
// would enter a record must be ASCII (the restricted digest encoding); other
// input is refused as unsupported_fixture_encoding after all other checks.
type Ledger struct {
	universes      map[string][]string
	grants         []Grant
	profiles       map[string]bool
	profileSources map[[2]string]bool
	sourceDigest   string
	head           string

	artifacts        map[string]Artifact
	proposals        map[string]Proposal
	states           map[string]string
	scopes           map[string]Scope
	scopeHeads       map[string][]string
	scopeAuthority   map[string]string
	snapshots        map[string]Snapshot
	plans            map[string]Plan
	materiality      map[string]Materiality
	materialityHeads map[string][]string
	adjudicated      map[string]selection // records an independent adjudicator selected
	adoptions        map[string]adoption  // by adopting snapshot
	participation    []Participation      // append-only
	distinctness     map[string]Distinctness
	settlements      map[string]Settlement
	reopenings       map[string]Reopening
	blockCuts        map[string]int           // participation recorded before the block act that made a snapshot
	entryGrants      map[Participation]*Grant // the grant each entry was made under
	actGrants        map[string][]*Grant      // by record or snapshot: the grants of those who made it, as held then
	reviewCuts       map[string]int           // participation recorded when each review was made
	reviewHeads      map[string]string        // selected review by artifact
	reviews          map[string]Review
	findings         map[string]Finding
	transitions      map[string]transition
	questions        map[string]Question
	observations     map[string][]Observation
	observationIDs   map[string]bool
	partialScopes    map[string]PartialScope
	manifests        map[string]Manifest
	frozen           map[string][]byte // exported bundle by manifest
}

// transition links an effective head to its predecessor for later review-history walks.
type transition struct {
	before            string
	plan, materiality string
}

// NewLedger builds a ledger whose only effective snapshot is empty.
func NewLedger(universes map[string][]string, grants []Grant, artifacts []Artifact) (*Ledger, error) {
	l := &Ledger{
		universes: map[string][]string{}, profiles: map[string]bool{}, profileSources: map[[2]string]bool{},
		grants: []Grant{}, artifacts: map[string]Artifact{}, proposals: map[string]Proposal{}, states: map[string]string{},
		scopes: map[string]Scope{}, scopeHeads: map[string][]string{}, scopeAuthority: map[string]string{},
		snapshots: map[string]Snapshot{}, plans: map[string]Plan{}, materiality: map[string]Materiality{},
		materialityHeads: map[string][]string{}, adjudicated: map[string]selection{}, adoptions: map[string]adoption{}, participation: []Participation{},
		distinctness: map[string]Distinctness{}, settlements: map[string]Settlement{},
		reopenings: map[string]Reopening{}, reviewCuts: map[string]int{}, blockCuts: map[string]int{},
		entryGrants: map[Participation]*Grant{}, actGrants: map[string][]*Grant{},
		reviewHeads: map[string]string{}, reviews: map[string]Review{}, findings: map[string]Finding{}, transitions: map[string]transition{},
		questions: map[string]Question{}, observations: map[string][]Observation{}, observationIDs: map[string]bool{},
		partialScopes: map[string]PartialScope{}, manifests: map[string]Manifest{}, frozen: map[string][]byte{},
	}
	for source, ids := range universes {
		l.universes[source] = sorted(ids)
		if len(ids) == 0 || !sortedUniqueIDs(l.universes[source]) {
			return nil, refuse("invalid_source_universe")
		}
	}
	human := map[string]bool{}
	for _, g := range grants {
		if was, seen := human[g.Actor]; seen && was != g.Human {
			return nil, refuse("inconsistent_actor_identity")
		}
		human[g.Actor] = g.Human
		g.Profiles, g.Sources = slices.Clone(g.Profiles), slices.Clone(g.Sources)
		l.grants = append(l.grants, g)
		for _, p := range g.Profiles {
			l.profiles[p] = true
			for _, s := range g.Sources {
				l.profileSources[[2]string{p, s}] = true
			}
		}
	}
	var err error
	if l.sourceDigest, err = Digest(l.universes); err != nil {
		return nil, err
	}
	genesis := Snapshot{Active: [][2]string{}, SourceDigest: l.sourceDigest, Blockers: []string{}, Disposition: []string{}}
	if l.head, err = Digest(genesis); err != nil {
		return nil, err
	}
	l.snapshots[l.head] = genesis
	for _, a := range artifacts {
		if err := l.RegisterArtifact(a); err != nil {
			return nil, err
		}
	}
	return l, nil
}

// Head is the current effective governance snapshot.
func (l *Ledger) Head() string { return l.head }

// RegisterArtifact adds an immutable rendering slot to the dependency index.
func (l *Ledger) RegisterArtifact(a Artifact) error {
	if !l.profileSources[[2]string{a.Profile, a.Source}] {
		return refuse("unknown_profile")
	}
	a.Occurrences = sorted(a.Occurrences)
	if _, exists := l.artifacts[a.ID]; exists {
		return refuse("artifact_identity_already_exists")
	}
	if len(a.Occurrences) == 0 || !sortedUniqueIDs(a.Occurrences) {
		return refuse("invalid_artifact_scope")
	}
	for _, o := range a.Occurrences {
		if !slices.Contains(l.universes[a.Source], o) {
			return refuse("invalid_artifact_scope")
		}
	}
	if err := encodable(a); err != nil {
		return err
	}
	l.artifacts[a.ID] = a
	return nil
}

// Index is the exact artifact and selected-review dependency index digest.
func (l *Ledger) Index() string {
	rows := [][2]any{}
	for _, id := range keys(l.artifacts) {
		var selected any
		if review, ok := l.reviewHeads[id]; ok {
			selected = review
		}
		rows = append(rows, [2]any{l.artifacts[id], selected})
	}
	d, err := Digest(rows)
	if err != nil {
		panic("decisions: stored artifact is not encodable: " + err.Error())
	}
	return d
}

func (l *Ledger) proposal(ref string) (Proposal, error) {
	p, ok := l.proposals[ref]
	if !ok {
		return Proposal{}, refuse("unknown_proposal")
	}
	return p, nil
}

func (l *Ledger) pending(ref string) bool {
	return l.states[ref] == "proposed" || l.states[ref] == "deferred"
}

// open reports a proposal that has not taken effect. Evidence on a rejected one
// stays reviewable and binding, though it can never be adopted.
func (l *Ledger) open(ref string) bool { return l.pending(ref) || l.states[ref] == "rejected" }

func (l *Ledger) checkHead(expected string) error {
	if expected != l.head {
		return refuse("stale_governance")
	}
	return nil
}

// encodable refuses input the restricted digest encoding cannot represent.
func encodable(values ...any) error {
	_, err := Digest(values)
	return err
}

// blank matches Python's str.strip(), which also strips U+001C..U+001F.
func blank(s string) bool {
	return strings.TrimFunc(s, space) == ""
}

// space matches the reference's str.isspace.
func space(r rune) bool { return unicode.IsSpace(r) || (r >= 0x1c && r <= 0x1f) }

// sorted returns a non-nil sorted copy.
func sorted(xs []string) []string {
	out := append([]string{}, xs...)
	sort.Strings(out)
	return out
}

// sortedUniqueIDs checks a sorted list for repeats. Unlike the fixture
// validator it accepts "" as an ID, as the reference does.
func sortedUniqueIDs(xs []string) bool {
	for i := 1; i < len(xs); i++ {
		if xs[i] == xs[i-1] {
			return false
		}
	}
	return true
}

func keys[V any](m map[string]V) []string {
	out := make([]string, 0, len(m))
	for k := range m {
		out = append(out, k)
	}
	sort.Strings(out)
	return out
}

func clonePtr(p *string) *string {
	if p == nil {
		return nil
	}
	v := *p
	return &v
}

func value(p *string) string {
	if p == nil {
		return ""
	}
	return *p
}
