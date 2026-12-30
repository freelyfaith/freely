// Command freely exercises the synthetic Go conformance slice; no Scripture generation.
package main

import (
	"encoding/json"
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

func main() {
	if len(os.Args) != 2 {
		fmt.Fprintln(os.Stderr, "usage: freely fixture-run | fixture-check | trace-check (JSON on stdin)")
		os.Exit(2)
	}
	var err error
	switch os.Args[1] {
	case "fixture-run":
		var in input
		if err = decisions.Decode(os.Stdin, &in); err == nil {
			result := run(in.Fixture, in.Request)
			err = write(os.Stdout, result)
			if err == nil && result.Error != "" {
				err = fmt.Errorf("fixture refused: %s", result.Error)
			}
		}
	case "fixture-check":
		err = check(os.Stdin, os.Stdout)
	case "trace-check":
		err = traceCheck(os.Stdin, os.Stdout)
	default:
		err = fmt.Errorf("unsupported command")
	}
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}
