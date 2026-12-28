package main

import (
	"flag"
	"fmt"
	"io"
	"os"
)

var version = "v0.0.0-dev"

func main() {
	os.Exit(run(os.Stdout, os.Stderr, os.Args[1:]))
}

func run(stdout io.Writer, stderr io.Writer, args []string) int {
	fs := flag.NewFlagSet("hello", flag.ContinueOnError)
	fs.SetOutput(io.Discard)

	var showVersion bool
	fs.BoolVar(&showVersion, "version", false, "print version")
	fs.BoolVar(&showVersion, "v", false, "print version")

	if err := fs.Parse(args); err != nil {
		fmt.Fprintf(stderr, "hello: %v\n", err)
		return 2
	}

	if fs.NArg() > 0 {
		fmt.Fprintf(stderr, "hello: unexpected argument: %s\n", fs.Arg(0))
		return 2
	}

	if showVersion {
		fmt.Fprintln(stdout, version)
		return 0
	}

	fmt.Fprintln(stdout, "Hello, world!")
	return 0
}
