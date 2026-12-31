# Implementation Plan: On-Demand Demo CD

**Branch**: `cursor/on-demand-demo-cd-a4b6` | **Date**: 2026-12-31 | **Spec**: [spec.md](./spec.md)

**Input**: Feature specification from `/specs/005-on-demand-demo-cd/spec.md`

**Note**: Spec Kit **short** path — this plan is the technical design artifact. No separate `research.md` / `data-model.md` / new contracts. This docs PR does **not** implement the workflow or change infra.

## Summary

Add on-demand create and destroy for the existing `demo` stack from GitHub Actions. Operator launches `workflow_dispatch` (never on push), picks `develop` or `main`, and picks `create` or `destroy`. Create applies `infra/envs/demo`, builds and pushes `demo-sec-signals-worker`, and uploads the latest `V` 10-K only when `raw/edgar/` is empty so the existing S3 → EventBridge → Step Functions path runs. Destroy tears the stack down so OpenSearch is not left on. Prerequisites: remote S3 Terraform backend, and GitHub → AWS via OIDC.

## Technical Context

**Language/Version**: YAML workflow; existing Python 3.12 CLI for the `V` upload; Terraform `>= 1.5` for `demo`.

**Primary Dependencies**: GitHub Actions `workflow_dispatch`; `aws-actions/configure-aws-credentials` (OIDC); Terraform AWS provider; Docker/ECR; existing `sec-signals ingest`.

**Storage**: Demo lake `demo-sec-signals-lake` unchanged. New S3 bucket (plus lock) for Terraform state, separate from the lake.

**Testing**: No new unit tests required for YAML. Implementation PR: `terraform fmt/validate` on the backend block; workflow lint optional. Live proof is manual (Jorge): create → SFN `SUCCEEDED`; destroy → collection gone.

**Target Platform**: GitHub-hosted runner → AWS `eu-west-1`, account of the existing demo.

**Project Type**: CI/CD + small Terraform backend/OIDC bootstrap. No change to RAG, schema, or ingest semantics.

**Performance Goals**: Create finishes when `demo-index-emit` is terminal. One `V` 10-K, not five tickers.

**Constraints**: `workflow_dispatch` only; create and destroy are separate runs; OIDC not long-lived keys; runtime stays on AWS; no staging; no chat/RAGAS; `main` create fails until the live stack is on `main`.

**Scale/Scope**: One environment (`demo`). One filing for the smoke path.

## Constitution Check

*GATE: Must pass before implementation.*

| Principle | Gate | Status |
|-----------|------|--------|
| **I. Hermetic Qualitative Signals** | CD does not change factor schema or emit path | **PASS** |
| **II. Auditable Provenance** | Seed upload uses existing ingest writer (`raw/edgar/{cik}/{accession}/`) | **PASS** |
| **III. Phased Scope Discipline** | Demo create/destroy only; no ranking, chat, or staging | **PASS** |
| **IV. Verifiable Quality Gates** | Live success = SFN `SUCCEEDED` + no schema `FileNotFoundError`; CI tests unchanged | **PASS** |
| **V. Research Signals, Not Advice** | Untouched | **PASS** |
| **Tech constraints** | Terraform remains canonical IaC; AWS runtime; OIDC for deploy identity | **PASS** |

**Gate evaluation**: PASS. Remote state and OIDC are required so Terraform can run from ephemeral runners without long-lived keys.

## Technical Decisions

### 1. One workflow, two actions

| Decision | Choice |
|----------|--------|
| Trigger | `.github/workflows/demo-cd.yml` with `on.workflow_dispatch` only. Do **not** add `push` / `pull_request`. Leave `.github/workflows/ci.yml` as tests-only. |
| Inputs | `action`: choice `create` \| `destroy` (required). Branch is the ref selected in the Actions “Use workflow from” control (`develop` or `main`). |
| Runs | One job path per dispatch. Create never calls destroy. Destroy never applies or ingests. |
| Why not two files | Spec allows two workflows or one with an action input. One file is easier to explain and keeps both buttons on the same dispatch form. |

### 2. `main` guard

If `github.ref` is `refs/heads/main` and the live stack is missing (`Dockerfile` or `infra/envs/demo` apply path not present on that ref), fail immediately with: `main does not yet contain the live stack; promote develop first`. Today `main` has no `Dockerfile`; live wiring lives on `develop`.

### 3. Remote Terraform state (prerequisite)

Today `infra/envs/demo` has no `backend` block; state is local (`*.tfstate` gitignored). Ephemeral runners cannot reuse that.

| Item | Choice |
|------|--------|
| Backend | S3 backend on `infra/envs/demo`, key `demo/terraform.tfstate`, encryption on, lockfile or DynamoDB lock |
| Bucket | Dedicated state bucket, **not** `demo-sec-signals-lake`, so destroy cannot delete state |
| Bootstrap | Create the state bucket (and lock table if used) once, outside the `demo` destroy lifecycle. Migrate existing local state into that backend before the first Actions apply. |
| Task order | This is a **prerequisite task**. Do not implement create/destroy until `terraform init` on a clean runner sees remote state. |

### 4. GitHub → AWS via OIDC (prerequisite)

| Item | Choice |
|------|--------|
| Auth | IAM OIDC provider `token.actions.githubusercontent.com`. Role trusted for `repo:JLaborda/fintech-sec-rag-agent` on refs `develop` and `main`. Workflow `permissions: id-token: write` plus `contents: read`. |
| Secrets | Store **role ARN** and region as GitHub variables, not `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. `SEC_EDGAR_USER_AGENT` remains a GitHub secret for the `V` upload. |
| Runtime | Fargate, Lambda, Bedrock, S3, OpenSearch stay on AWS. OIDC is only the deploy identity. |

### 5. Create sequence

1. Guard `main` (decision 2).
2. OIDC assume role.
3. `./scripts/package_emit_lambda.sh` (same as `docs/phase1-e2e-aws.md`).
4. `terraform init` + `terraform apply` in `infra/envs/demo` with `aws_region=eu-west-1` and `lambda_package_path` pointing at `dist/emit_lambda.zip`.
5. Build `Dockerfile` from repo root, login to ECR, push `$(terraform output -raw ecr_repository_url):latest` (task definition already defaults to `:latest`).
6. List `s3://$(terraform output -raw bucket)/raw/edgar/`. If **any** object exists, skip ingest. If empty, `pip install` the package and run `sec-signals ingest --tickers V` with `SEC_SIGNALS_RAW_BUCKET` and `SEC_EDGAR_USER_AGENT`. Do **not** pass `V,MA,PYPL,XYZ,COIN`.
7. If a new object was uploaded, wait until the matching `demo-index-emit` execution is `SUCCEEDED` (fail on `FAILED` / `TIMED_OUT` / `ABORTED`). Then confirm CloudWatch `/sec-signals/demo` for that run does not contain `FileNotFoundError` and `signal-emission.schema.json`.
8. If ingest was skipped, create still succeeds after apply + image push; do not require a new SFN execution.

On-ingest stays the existing lake event. CD does not call `sec-signals emit` or start Step Functions by hand.

### 6. Destroy sequence

1. Same `main` guard and OIDC.
2. `terraform init` + `terraform destroy` in `infra/envs/demo` (`-auto-approve` in Actions).
3. Confirm the OpenSearch Serverless collection `demo-chunks` is gone (and `demo-index-emit` is gone). Fail if the collection still exists.

State bucket and OIDC role stay; they are not part of the `demo` env.

### 7. Empty-lake check

“Lake is empty” = zero keys under `raw/edgar/`. Glue/Athena/`curated/` objects do not count. Existing writer is immutable; skipping when the filing is present avoids a no-op re-put that would not fire a new Object Created if bytes are identical, and avoids ingesting four extra tickers.

## Project Structure

### Documentation (this feature)

```text
specs/005-on-demand-demo-cd/
├── spec.md
├── plan.md
├── tasks.md
└── checklists/requirements.md
```

### Source Code (implementation later; not this PR)

```text
.github/workflows/demo-cd.yml          # NEW workflow_dispatch create/destroy
infra/envs/demo/backend.tf             # NEW S3 backend (or backend block in main.tf)
infra/bootstrap/tfstate/               # NEW optional: state bucket + lock, not destroyed with demo
infra/bootstrap/github-oidc/           # NEW optional: OIDC provider + deploy role
docs/phase1-e2e-aws.md                 # later: point operators at the workflow; keep manual path as fallback
```

**Structure Decision**: Keep demo Terraform where it is. Add backend + a dispatch workflow. Bootstrap for state/OIDC stays outside `demo` so destroy cannot remove the runner’s ability to talk to state or AWS.

## Complexity Tracking

> No constitution violations requiring justification.

| Violation | Why Needed | Simpler Alternative Rejected Because |
|-----------|------------|-------------------------------------|
| — | — | — |

## Validation (after implementation, not this docs PR)

1. Dispatch create on `develop` with empty `raw/edgar/`. Expect apply, image push, one `V` upload, `demo-index-emit` = `SUCCEEDED`, logs without `FileNotFoundError` for `signal-emission.schema.json`.
2. Dispatch create again. Expect skip upload; still one `V` filing.
3. Dispatch destroy. Expect `demo-chunks` gone.
4. Dispatch create on `main` (live stack still only on `develop`). Expect fail with the promote message.
5. Push a commit. Expect `ci` only; no create/destroy run.

## Implementation Notes (non-goals)

- Do **not** add staging.
- Do **not** implement chat or RAGAS.
- Do **not** put long-lived AWS keys in GitHub.
- Do **not** destroy in the create run.
- This Spec Kit PR adds docs only.
