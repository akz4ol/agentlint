# Verifying AgentLint’s baseline decision

The gate removes every finding whose stable fingerprint occurs in the baseline.
It compares the remaining severities with the failure threshold first, then the
warning threshold. Both thresholds are inclusive. The value `none` disables a
threshold. If neither matches, strict parse errors produce exit 4. Otherwise
the scan passes.

## What each check establishes

- [Gate.antt](src/Gate.antt) proves lookup by equality, order and multiplicity
  of retained findings, idempotence, inclusive ranking, and status and exit
  precedence for arbitrary finite lists and both threshold settings. It models
  fingerprints as abstract numeric identities. `rattle-refines` connects
  the model to the [numeric contract](rattle/specs/Lib.antt). The symbolic
  link [Kernel.antt](src/Kernel.antt) keeps that contract shared.
- [verify.py](verify.py) runs the [existing CLI regression suite](../tests/baseline-cli.test.ts)
  from the current checkout. It generates 108 AnTT equalities from actual
  status, process exit, JSON exit and per-severity counts, then checks them
  together with the proofs without reusing the AnTT proof cache.
- [comparison.csv](comparison.csv) records the same matrix on the
  [original](https://github.com/akz4ol/agentlint/tree/ba2535571fc337b2ff7f742eafeb2a6adb03005b)
  and [fixed](https://github.com/akz4ol/agentlint/tree/11061d4138498adc52716b66f4574a892ed2a8d8)
  revisions. For each of four failure thresholds, each severity is absent,
  suppressed or retained. Warnings are set to medium. The historical replay
  must reject exactly 11 incorrect failures and four stale warnings.
- [lib.rt](rattle/src/lib.rt) takes severity ranks and baseline membership bits.
  Its Rattle contracts cover the decision after fingerprint lookup. Only a
  successful proved Bazel build verifies this implementation. The optional
  [Rust smoke test](check-body.py) checks the executable statements against
  the matrix without the contracts.

These checks do not prove TypeScript semantics, fingerprint construction,
configuration parsing, or file I/O. Keep the CLI tests alongside the proofs.
A policy change needs review of the independent table, CLI behavior and
historical comparison before changing expected results.

## Local AnTT check

Use Node 22, Python 3, rustup and a C compiler. From the AgentLint root:

```sh
git clone https://github.com/anthropics/rattle.git rattle-src
git -C rattle-src checkout --detach 3237c1496bb7566637d2bacf51c67d8c984d4e56
(cd rattle-src/antt && cargo build --locked -p antt)
npm ci --ignore-scripts
ANTT="$PWD/rattle-src/antt/target/debug/antt" python3 verification/verify.py
```

The [AnTT workflow](../.github/workflows/antt.yml) runs this check on pull
requests and pushes to main. For the model alone, use
`cd verification && antt check --no-cache src` with the checker on PATH.

## Rattle compiler check

Use [upstream’s supported x86-64 Linux environment](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/README.md#building-from-source)
with AVX2 and Bazelisk. From the AgentLint root with the pinned checkout above:

```sh
(cd rattle-src/antt && rustup target add x86_64-unknown-linux-musl)
(cd rattle-src/rattle && ./bootstrap.sh)
(cd verification/rattle && bazel build --jobs=2 --define checked=off //:agentlint)
```

The [compiler workflow](../.github/workflows/rattle.yml) splits upstream’s
bootstrap across hosted jobs. The second job compares the stage 4 and 5 builds
before using the compiler. A rerun of the same workflow run can reuse saved
stage 1 evaluation work. The cache keys for completed compiler binaries include
the upstream commit and bootstrap script hash. The Bazel option `checked=off`
disables reuse of upstream precomputed proof archives. It leaves verification
enabled. The Rattle toolchain remains a research preview with a documented
[trusted base](https://github.com/anthropics/rattle/blob/3237c1496bb7566637d2bacf51c67d8c984d4e56/rattle/docs/THREAT_MODEL.md).
