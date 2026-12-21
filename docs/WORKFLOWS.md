# 🔄 MacroMapper workflows

<a id="macromapper-workflows"></a>

## New GitHub issues

[Triage Project](../.github/workflows/triage-project.yml) asks Infrastructure to add opened or reopened issues to the JudeVerse board. For new issues, Infrastructure also calls [Clerk Kent](https://github.com/VanillaIceCube/agent-hub/blob/main/agents/clerk-kent/README.md) to fill missing fields and link related work. RoboCop maintains its own alert tickets.

If triage fails, [rerun Triage Project](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/SETUP.md#recovery-and-integrations) on `main` with the existing issue number. Reopening only checks board membership.

<a id="on-pull-requests"></a>

## 🔍 On pull requests

```mermaid
flowchart TD
    pr["PR to any branch except env-prod<br/>Opened, updated, reopened or ready for review"]
    subgraph gates["Independent gates"]
        lints["Lints<br/>Frontend and backend lint"]
        tests["Tests<br/>Frontend, backend, automation and images"]
        codeql["CodeQL<br/>Detect scope and analyze selected languages"]
        dependency_vulnerability["Vulnerability<br/>GitHub Dependency Review"]
        dependency_malware["Malware<br/>Check npm and Python dependency changes"]
        secrets["Secret scan<br/>Gitleaks"]
    end
    subgraph reviewers["AgentHub reviewers · same-repo PRs only"]
        code_review["AI Code Review<br/>Obi-Wan Code-nobi reviews the diff"]
        build_review["AI Build Sheriff Review<br/>Lint Eastwood reviews lint and test evidence"]
        security_review["AI Security Review<br/>RoboCop reviews scanner evidence"]
    end
    subgraph outcome["CI result"]
        result["Required CI<br/>Require all gates and applicable reviews"]
    end
    pr --> lints
    pr --> tests
    pr --> codeql
    pr --> dependency_vulnerability
    pr --> dependency_malware
    pr --> secrets
    dependency_vulnerability & dependency_malware --> code_review
    lints & tests --> build_review
    codeql & dependency_vulnerability & dependency_malware & secrets --> security_review
    lints & tests & codeql & dependency_vulnerability & dependency_malware & secrets & code_review & build_review & security_review --> result
    result --> pr_status["PR status<br/>Checks and review results"]
```

The [local CI workflow](../.github/workflows/ci-orchestrator.yml) defines the triggers and job dependencies. Its `Required CI` job loads [Infrastructure’s policy](https://github.com/VanillaIceCube/infrastructure/blob/main/.github/scripts/require-ci.js) from `main`. All six independent gates must pass. The PR head repository name and ID determine whether the three reviews must pass (same repository) or skip (fork). Conflicting or missing identity fails the check. See [Infrastructure’s shared gates](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/MAINTENANCE.md#shared-ci-for-applications) for the checks and evidence they return, and [AgentHub’s reviewer guide](https://github.com/VanillaIceCube/agent-hub/blob/main/docs/MAINTENANCE.md#-reviewers-and-alert-triage) for review publication.

<a id="pr-ci-completion-and-pushes"></a>

## 🚀 PR CI completion and pushes

```mermaid
flowchart TD
    subgraph policy["When PR CI completes"]
        run["CI run completes"] --> success{"Successful PR run?"}
        success -->|No| skip["Skip Dependabot policy evaluation"]
        success -->|Yes| evaluate["Check the current PR head and evaluate Dependabot Policy"]
        evaluate --> eligible{"Eligible Dependabot PR to main<br/>with required checks and approvals?"}
        eligible -->|Yes| enable["Request native auto-merge for the expected head"]
        eligible -->|No| normal["Do not request auto-merge"]
    end
    subgraph mainPush["When main receives a push"]
        main["Push to main"] --> updated["No push-triggered workflow on this branch"]
    end
```

### On push to env-prod or manual deploy

```mermaid
flowchart TD
    push["Push to env-prod"] --> pre["Verify release files against Infrastructure main and check the deployment target"]
    retry["Manually deploy the app from env-prod"] --> pre
    pre --> images["Build backend and frontend images<br/>and record immutable digests"]
    images --> bundle["Upload the release bundle over verified SSH"]
    bundle --> start["Back up the database, run migrations<br/>and start the app services"]
    start --> ready{"Backend and public readiness checks pass?"}
    ready -->|Yes| live["MacroMapper release is serving"]
    ready -->|No| offline["Take this app's services offline"]
```

<a id="scheduled-runs"></a>

## ⏰ Scheduled runs

```mermaid
flowchart TD
    midnight["Midnight Pacific every day"] --> codeql["CodeQL Alert"]
    midnight --> vuln["Vulnerability Alert"]
    midnight --> malware["Malware Alert"]
    codeql --> scan["Full CodeQL scan and upload"]
    codeql --> feed["Read open code-scanning alerts"]
    vuln --> deps["Read Dependabot vulnerabilities"]
    malware --> advisory["Classify malware advisories"]
    feed & deps & advisory --> triage["RoboCop reconciles each feed<br/>with issues in the calling repo"]
```

For manual dispatch, see [which alert runs scan or update tickets](https://github.com/VanillaIceCube/infrastructure/blob/main/docs/WORKFLOWS.md#manual-alert-runs).
