# Computer5: official self-hosted GitHub Actions runner

Researcher/requester: Anders Hellström. AI-assisted implementation.

## Cost and trust boundary

The working branch routes all three Python validation jobs exclusively to
the custom runner label `computer5-iq`. They run automatically only for
pushes to the exact owner-controlled `refactor/repository-wide-20261128`
and `draft/refactor-r86-inventory-splits-20261223` branches; there is no
pull-request trigger or GitHub-hosted fallback. Use computer5's completed
runner evidence before requesting any manual computer10 validation.
A draft run is not a promotion of the working branch. They retain
native diagnostic evidence on the guest disk, with neither Actions
artifact uploads nor Actions dependency caches. Other workflows in this
branch are manual-only and use the separate unprovisioned label
`computer5-iq-specialized`: do not assign this second label to the lint
runner. Those workflows may need container privileges, report build tools,
write credentials, or artifact storage, and require a separate decision.

The repository is public. GitHub advises against self-hosting persistent
runners for public repositories because untrusted workflows can execute
code on the runner. A job-level ref check and custom runner label are
**not** a security boundary against malicious workflows. Never register a
runner directly on the SecureBlue Kinoite desktop or grant it access to
the workstation's files, SSH agent, browser sessions, Docker socket,
private credentials, USB devices, or other LAN services.

Use a dedicated, disposable Linux virtual machine on computer5, with
network isolation, no shared host directories, no privileged container
access and a dedicated non-administrator Linux runner account. Ideally
restore a clean VM snapshot and register an ephemeral runner for each
job; three jobs require three separate registrations when ephemeral.
A persistent registration carries additional risk even if workflow
triggers are limited. No inbound ports are required by the runner.
Set fork-workflow approval to require review for all outside
contributors before registering, and never approve untrusted jobs.
Use a private runner repository or stronger organization runner-group
restrictions if these public-repository risks are unacceptable.

The current official billing documentation says standard public
repository compute and self-hosted runners are free, but other usage
such as shared artifact storage may be charged. Review your account's
billing usage and set a GitHub Actions budget at the lowest permitted
amount, with **Stop usage when budget limit is reached** enabled.
A notification-only budget is not a spending limit. A newly created
budget does not cover earlier usage in the same billing cycle. The
runner cannot reverse an existing bill.

This working-branch change does not rewrite `main` or any other
branches, cancel previously submitted jobs, or alter account billing.
Inspect other workflow definitions, disable unused workflows under the
Actions tab (especially historical report and proof jobs), and cancel
unneeded pending or running jobs. Do not disable the entire Actions
feature if the official self-hosted runner must work.

Official references:

- https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/add-runners
- https://docs.github.com/en/actions/how-tos/manage-runners/self-hosted-runners/configure-the-application
- https://docs.github.com/en/actions/concepts/billing-and-usage
- https://docs.github.com/en/billing/how-tos/set-up-budgets

## One-time guest VM setup

Use an Ubuntu 24.04 LTS x86-64 guest (recommended), or another isolated
Linux guest. The lint workflow requires pre-provisioned versioned
executables `python3.12` and `python3.13` in the dedicated runner account's
PATH. The GitHub setup-python binary distributor rejected SecureBlue 45;
the job no longer uses that action or the default unversioned Python.
Do not run these commands directly on the SecureBlue host. As the guest
administrator:

```bash
sudo apt update
sudo apt install --no-install-recommends \
  git curl ca-certificates tar gzip make time shellcheck jq \
  chktex lacheck coreutils util-linux tmux python3.12 python3.12-venv
sudo adduser --disabled-password --gecos '' iqrunner
```

Do not give iqrunner sudo access or Docker group membership. Provision
Python 3.13 through a maintained package source or managed interpreter
installer inside the guest. If the guest already has Homebrew, its
versioned formulas support Linux x86-64:

```bash
brew install python@3.12 python@3.13
```

Alternatively, if the guest administrator has installed a trusted recent
uv executable, `uv python install 3.12 3.13` installs versioned user-local
interpreters. Verify that the runner account (not merely the guest
administrator) can find all dependencies at start-up:

```bash
for tool in python3.12 python3.13 make shellcheck chktex lacheck jq; do
    command -v "$tool" || echo "MISSING: $tool"
done
python3.12 --version
python3.13 --version
python3.12 -c 'import ssl, venv, ensurepip; print(ssl.OPENSSL_VERSION)'
python3.13 -c 'import ssl, venv, ensurepip; print(ssl.OPENSSL_VERSION)'
```

These checks do not register or start a runner. Configure its PATH before
registration or restart if the environment changes. The job checks the
exact Python minor versions and creates fresh isolated environments; it
does not install interpreters, change host packages or use the default
system Python. A different patch release or library build may require
a new documented native calibration.

As the repository owner, visit
[Settings → Actions → Runners](https://github.com/AndersH3/composite_iq_checked_claims/settings/actions/runners).
Choose **New self-hosted runner → Linux → x64**. In the guest runner
account's home directory, execute the version-specific download,
checksum-verification and extraction commands that GitHub displays. Use
the current version from GitHub, not a stale hardcoded download URL.
Adapt its configuration command as follows (its token is temporary and
must remain private):

```bash
mkdir -p "$HOME/actions-runner"
cd "$HOME/actions-runner"
# Follow the GitHub-displayed download, SHA-256 check and extraction here.
read -rs RUNNER_TOKEN
printf '\n'
./config.sh --url https://github.com/AndersH3/composite_iq_checked_claims \
  --token "$RUNNER_TOKEN" --name computer5-iq \
  --no-default-labels --labels computer5-iq --unattended
unset RUNNER_TOKEN
```

Do not paste your registration token into chat, commit it, or log it.
Register a separate ephemeral instance with `--ephemeral` when using
the safer one-job lifecycle, then re-register after each job on a fresh
guest. Keep the VM isolated in either mode. Removing default labels
reduces unintended matches but does **not** prevent targeted malicious
workflows.

Start interactively with the vendor-provided `./run.sh` after checking
the signed release and vendor documentation. The runner distribution
scripts are vendor code, not repository-maintained shell scripts.
Alternatively, for a persistent service **only inside the isolated VM**,
the guest administrator runs from the extracted runner directory:

```bash
sudo ./svc.sh install iqrunner
sudo ./svc.sh start
sudo ./svc.sh status
```

GitHub should show the runner online/idle with label `computer5-iq`.
The runner account needs write access only to its own work and local
evidence directories. Do not change host permissions or grant the job
account sudo. The VM, runner and actual
job execution must be confirmed on computer5; this document does not
claim that they are installed.

## Disk-space warning on an immutable host

An immutable ComposeFS root can report zero writable space even when the
runner account's writable filesystem has ample capacity. Check the actual
work, temporary and evidence paths (`df -hT "$HOME" /tmp
"$HOME/Git/actions-runner"`) rather than attempting to modify the immutable
root. A true shortage on the writable volume must still be resolved before
starting another job. This diagnostic does not make host registration safe;
use the isolated guest described above. The three Python jobs use a pinned
Node.js 24-compatible checkout v5 revision, retaining read-only token
permissions and `persist-credentials: false`.

## Required native baseline and evidence

The full-native job uses isolated pinned Python environments and runs
the same `make check` target as computer10, including both LaTeX
analyzers and the exact mandatory negative controls. Two other jobs
retain the Python 3.12 cross-version lint and Dask smoke execution from
the prior workflow. No smoke computation writes into the authoritative
published checkout outside the Actions work directory.

Native evidence remains under the guest account's
`$HOME/validation-logs/repository-refactor-20261128/`, with directory
`actions-RUN_ID-RUN_ATTEMPT/`, and a corresponding compressed archive.
The `50-percent-gate.txt` is separately retained in the run directory.
The jobs use no cloud artifact or cache services. Back up evidence before
destroying an ephemeral guest. Do not publish unreviewed logs, credentials
or internal paths.

Keep each accepted complete native baseline in its own real directory.
For R88 the gate uses
`$HOME/validation-logs/repository-refactor-20261128/accepted-baseline-r88`;
the original `accepted-baseline` directory remains the R83 evidence.
The gate verifies both complete pip-freeze inventories and each report
against the exact tracked Python inventory at its recorded Git commit.
With the requester's 2026-12-23 approval, additive module splits may add
fully analyzed files; all original paths must remain, and additions are
reported explicitly. If the new guest cannot reproduce the prior
environment, establish a documented native calibration first.
An absent baseline, incomplete report, dirty checkout or mismatched
environment is **not** a reduction pass. Native validation still creates
its evidence before the percentage gate runs. Never advance the accepted
baseline automatically. After mandatory validation and an actionable
gate pass, review the exact revision and choose the accepted baseline.

The repository includes a manual, zero-Actions fallback for development
and calibration inside the guest:

```bash
git ls-files -z '*.sh' | xargs -0 -r shellcheck --severity=warning
bash -n scripts/run_computer5_validation.sh
read -r REVISION
read -r EXPECTED_COMMIT
read -r BASELINE_RUN
bash scripts/run_computer5_validation.sh \
  "$REVISION" "$EXPECTED_COMMIT" "$BASELINE_RUN"
```

For this manual route, use a reviewed clean checkout of the refactor
branch with Python 3.13 environments `.venv` and `.venv-prospector`
installed using `requirements-analysis.txt` and
`requirements-prospector.txt`, respectively. It does not fetch branches
or register an Actions runner. The optional third argument is omitted
for calibration only. Use tmux if disconnecting. It refuses to overwrite
earlier archives and locks against overlapping runs.

## Actionable reduction policy (requester approval 2026-12-22)

The comparator retains all original raw counts. It separately computes
actionable counts with only reviewed non-actionable exceptions:

- Ruff: no more than one exact S603 warning at the reviewed shell-free
  subprocess boundary in reporting/provenance.py. Source changes at that
  boundary need renewed security review.
- Prospector: use the separately executed coherent profile with the
  mandatory exact raw-equivalence check (D203/D213 conflict), then
  separately count up to two intentional D103 control diagnoses per
  deliberate fixture.
- Pylint: cap known protected fixture findings at their reviewed
  multiplicities (seven: R0902, R0124, R1716 on the two named fixtures).
  New findings beyond those caps remain actionable.
- Annotated BasedPyright: subtract only the exact required control
  findings verified by the existing exact-control gate.
- Both Flake8 metrics: use original counts without new exceptions.
- Individually reviewed exact type and structural interface diagnostics
  (requester approval 2026-12-23): the source-bound register
  `reviewed-lint-findings.json` records every reviewed Pylint C0123/R0903
  and corresponding coherent Prospector diagnosis with the exact Git
  blob, path, location, anchor and reason. An unlisted or changed blob
  remains actionable; do not exclude the rule or entire source file.
  The comparator applies the same register to both revisions. R83 and
  the R86 candidate contain the same 35 Pylint (13 exact type, 22
  interface-only class) and 10 coherent Prospector reviewed findings.
  Native raw diagnostics are not removed by this policy, and no code
  reduction is credited for reclassification.

Each actionable metric must reach at most floor(baseline/2); zero must
stay zero. Raw Prospector, coherent Prospector, Pylint, Ruff, both Flake8
series, upstream and annotated BasedPyright remain visible independently.
Do not redefine the metric for subsequent cycles or suppress analyzers
to obtain a pass. The accepted baseline remains unchanged on a failed
percentage gate. This is separate from the mandatory correctness and
negative-control gates, which still must pass without exception.


## Runner-first validation (2026-12-23)

The extended analysis job first runs the candidate's complete mandatory
checks. The explicitly accepted R88 commit is
`025f9a291ad1ce37a06ea93f3a8e6865517f9f25`, independently confirmed
on computer5 (run 51459854419) and computer10 (R88 native archive).
The admission-only branch runs a dedicated computer5 job to recheck
R83-to-R88 and copy the existing R88 evidence into the versioned baseline
directory. It is not a new lint-reduction cycle. Both source runs and
their archives remain intact. If the original evidence is missing, a
normal future candidate job can measure only the explicitly accepted
R88 source in a disposable detached worktree, with the same two installed
analysis environments. Existing evidence is never overwritten.

The unchanged comparator requires the exact source inventory, dependency
environment, raw results, reviewed controls and mandatory gates, and
enforces the 50% actionable thresholds against R88: at most 27 Pylint,
12 Prospector, and zero for the other actionable series. Computer10
remains an independent verification machine, not the first test of a
new draft. No GitHub-hosted job or artifact storage is introduced.
