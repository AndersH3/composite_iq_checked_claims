# Formal proof sources

**Researcher/requester:** Anders Hellström.

The formal sources are organized by proof language. [Rocq](rocq/README.md)
is the active, separately kernel-checked formalization. [Lean](lean/README.md)
and [Isabelle](isabelle/README.md) are reserved directories; no proofs in
those languages are tracked at this revision.

- `rocq/library/`: shared mathematical lemmas and theorems.
- `rocq/analyses/`: four report-specific module collections.
- `rocq/analyses/sequential-conditional-means/{formalml,mathcomp,qbs}/`:
  probability-library-specific Rocq proofs and audit sources.
- [Canonical ordered Rocq manifest](rocq/canonical-modules.txt) and
  [proof-by-proof register](rocq/PROOF_REFACTOR_REGISTER.md).
- [Source relocation map](rocq/SOURCE_RELOCATION_20261224.tsv):
  original path, new path and accepted R88 Git blob SHA for each moved
  file. Every `.v` source is preserved byte for byte.

The accepted R88 source and validation evidence remain in Git history.
The layout change does not rerun simulations, alter theorem statements
or claim a new kernel check. Dated proof audits may quote original paths;
use the relocation map for their current locations. Compile using
[`scripts/compile_rocq.sh`](../scripts/compile_rocq.sh) after
ShellCheck, with the pinned proof toolchain.

> **AI disclosure:** AI-assisted repository organization and path updates.
