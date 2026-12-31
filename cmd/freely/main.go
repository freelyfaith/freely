// Command freely exercises the synthetic Go conformance slice; no Scripture generation.
package main

import (
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"

	"github.com/freelyfaith/freely/internal/decisions"
)

type input struct {
	Fixture decisions.Fixture `json:"fixture"`
	Request decisions.Request `json:"request"`
}

type outcome struct {
	Result any    `json:"result,omitempty"`
	Error  string `json:"error,omitempty"`
}

type conformanceCase struct {
	Name     string            `json:"name"`
	Fixture  string            `json:"fixture"`
	Request  decisions.Request `json:"request"`
	Expected outcome           `json:"expected"`
}

type suite struct {
	Kind     string                       `json:"kind"`
	Fixtures map[string]decisions.Fixture `json:"fixtures"`
	Cases    []conformanceCase            `json:"cases"`
}

func run(f decisions.Fixture, req decisions.Request) outcome {
	result, err := f.Run(req)
	if err != nil {
		return outcome{Error: err.Error()}
	}
	return outcome{Result: result}
}

func write(w io.Writer, v any) error {
	e := json.NewEncoder(w)
	e.SetIndent("", "  ")
	return e.Encode(v)
}

func check(r io.Reader, w io.Writer) error {
	var s suite
	if err := decisions.Decode(r, &s); err != nil {
		return err
	}
	if s.Kind != "synthetic-python-go-conformance-v1" || len(s.Cases) == 0 || len(s.Fixtures) == 0 {
		return fmt.Errorf("invalid conformance suite")
	}
	failures := []string{}
	seen := map[string]bool{}
	for _, c := range s.Cases {
		f, ok := s.Fixtures[c.Fixture]
		if !ok || c.Name == "" || seen[c.Name] || ((c.Expected.Result == nil) == (c.Expected.Error == "")) {
			return fmt.Errorf("invalid case %q", c.Name)
		}
		seen[c.Name] = true
		actual := run(f, c.Request)
		a, err := decisions.Digest(actual)
		if err != nil {
			return err
		}
		b, err := decisions.Digest(c.Expected)
		if err != nil {
			return err
		}
		if a != b {
			failures = append(failures, c.Name)
			fmt.Fprintf(os.Stderr, "mismatch %s: actual error=%q expected error=%q actual=%s expected=%s\n", c.Name, actual.Error, c.Expected.Error, a, b)
		}
	}
	if err := write(w, map[string]any{"kind": "synthetic_conformance_only", "cases": len(s.Cases), "passed": len(s.Cases) - len(failures), "failed": failures}); err != nil {
		return err
	}
	if len(failures) > 0 {
		return fmt.Errorf("conformance mismatch")
	}
	return nil
}

const usage = "usage: freely fixture-run | fixture-check | trace-check [--bundles FILE] | replay --manifest DIGEST (input on stdin)"

// replay verifies a frozen synthetic bundle without a ledger. The expected
// manifest ID must come from somewhere other than the bundle.
func replay(r io.Reader, w io.Writer, manifest string) error {
	// One byte past the bound is enough for replay to refuse an oversized input.
	payload, err := io.ReadAll(io.LimitReader(r, decisions.MaxBundleBytes+1))
	if err != nil {
		return err
	}
	out, err := decisions.ReplayFrozen(payload, manifest)
	if err != nil {
		return err
	}
	_, err = w.Write(out)
	return err
}

func command(args []string) error {
	switch {
	case len(args) == 1 && args[0] == "fixture-run":
		var in input
		if err := decisions.Decode(os.Stdin, &in); err != nil {
			return err
		}
		result := run(in.Fixture, in.Request)
		if err := write(os.Stdout, result); err != nil {
			return err
		}
		if result.Error != "" {
			return fmt.Errorf("fixture refused: %s", result.Error)
		}
		return nil
	case len(args) == 1 && args[0] == "fixture-check":
		return check(os.Stdin, os.Stdout)
	case len(args) == 1 && args[0] == "trace-check":
		return traceCheck(os.Stdin, os.Stdout, nil)
	case len(args) == 3 && args[0] == "trace-check" && args[1] == "--bundles":
		f, err := os.Create(args[2])
		if err != nil {
			return err
		}
		return errors.Join(traceCheck(os.Stdin, os.Stdout, f), f.Close())
	case len(args) == 3 && args[0] == "replay" && args[1] == "--manifest":
		return replay(os.Stdin, os.Stdout, args[2])
	}
	return errUsage
}

var errUsage = errors.New(usage)

func main() {
	err := command(os.Args[1:])
	if err == nil {
		return
	}
	fmt.Fprintln(os.Stderr, err)
	if errors.Is(err, errUsage) {
		os.Exit(2)
	}
	os.Exit(1)
}
