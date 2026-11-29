# 🔄 MacroMapper workflows

<a id="macromapper-workflows"></a>

<a id="on-pull-requests"></a>

## 🔍 On pull requests

```mermaid
flowchart LR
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
        branch_rules["Verify branch rules<br/>Check rule access on same-repo PRs"]
        auto_merge["Auto Merge<br/>Report the branch-rule result"]
    end
    pr --> lints
    pr --> tests
    pr --> codeql
    pr --> dependency_vulnerability
    pr --> dependency_malware
    pr --> secrets
    pr --> code_review
    lints & tests --> build_review
    codeql & dependency_vulnerability & dependency_malware & secrets --> security_review
    lints & tests & codeql & dependency_vulnerability & dependency_malware & secrets & code_review & build_review & security_review --> branch_rules
    branch_rules --> auto_merge
    auto_merge --> pr_status["PR status<br/>Checks and review results"]
```

### Inside the lint, test and CodeQL gates

```mermaid
flowchart LR
    subgraph Lints["Lints · checks selected by changed paths"]
        lints_changes["Detect Changes"]
        lints_lint_frontend["Lint Frontend (ESLint + Prettier)"]
        lints_lint_backend["Lint Backend (Ruff)"]
        lints_lint_results["Lint Results"]
        lints_changes --> lints_lint_frontend
        lints_changes --> lints_lint_backend
        lints_changes & lints_lint_frontend & lints_lint_backend --> lints_lint_results
    end
    subgraph Tests["Tests · checks selected by changed paths"]
        tests_changes["Detect Changes"]
        tests_frontend_tests["Frontend Tests (React)"]
        tests_backend_tests["Backend Tests (Django)"]
        tests_automation_tests["Automation Tests (Node)"]
        tests_development_images["Development image builds"]
        tests_test_results["Test Results"]
        tests_changes --> tests_frontend_tests
        tests_changes --> tests_backend_tests
        tests_changes --> tests_automation_tests
        tests_changes --> tests_development_images
        tests_changes & tests_frontend_tests & tests_backend_tests & tests_automation_tests & tests_development_images --> tests_test_results
    end
    subgraph CodeQL["CodeQL · checks selected by changed paths"]
        codeql_changes["Detect CodeQL Scope"]
        codeql_analyze_python["Analyze Python"]
        codeql_analyze_javascript["Analyze JavaScript/TypeScript"]
        codeql_analyze_actions["Analyze GitHub Actions"]
        codeql_changes --> codeql_analyze_python
        codeql_changes --> codeql_analyze_javascript
        codeql_changes --> codeql_analyze_actions
    end
```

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
    push["Push to env-prod"] --> pre["Verify pinned release source and deployment target"]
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
