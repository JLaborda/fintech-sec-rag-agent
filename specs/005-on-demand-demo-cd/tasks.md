---
description: "Task list for on-demand demo create/destroy CD"
---

# Tasks: On-Demand Demo CD

**Input**: Design documents from `/specs/005-on-demand-demo-cd/`

**Prerequisites**: plan.md (required), spec.md (required)

**Tests**: Not requested. Live proof is manual (Jorge) after implementation. This Spec Kit PR is docs only — do not implement these tasks here.

**Organization**: Foundational backend + OIDC first (blocks all stories), then create (US1), then destroy (US2).

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: US1 (create on demand), US2 (destroy on demand)
- Include exact file paths

## Path Conventions

- Workflows: `.github/workflows/`
- Demo Terraform: `infra/envs/demo/`
- Bootstrap (state / OIDC): `infra/bootstrap/`

---

## Phase 1: Setup

**Purpose**: Confirm the docs and the existing demo apply path before any CD work.

- [X] T001 Confirm `specs/005-on-demand-demo-cd/spec.md` and `plan.md` are the source of truth; do not add staging, chat, or RAGAS files.
- [X] T002 [P] Read current apply/push/ingest sequence in `docs/phase1-e2e-aws.md` and resource names in `infra/envs/demo/main.tf` (bucket, ECR, `demo-index-emit`).

**Checkpoint**: Scope frozen to `demo` create/destroy.

---

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Remote state and OIDC. Create/destroy on GitHub-hosted runners cannot start until these exist.

**⚠️ CRITICAL**: No user story work until this phase is complete.

- [ ] T003 Create a dedicated Terraform state bucket (and lock) **outside** the `demo` lake in `infra/bootstrap/tfstate/` so `terraform destroy` of `demo` cannot delete state. Do not reuse `demo-sec-signals-lake`.
- [ ] T004 Add an S3 `backend` for `infra/envs/demo` (new `infra/envs/demo/backend.tf` or a `backend` block) with key `demo/terraform.tfstate`. Migrate any existing local state into that backend. Runners must `terraform init` against remote state only.
- [ ] T005 [P] Add GitHub OIDC provider + deploy IAM role in `infra/bootstrap/github-oidc/` trusted for `repo:JLaborda/fintech-sec-rag-agent` refs `develop` and `main`. No IAM user access keys.
- [ ] T006 Store the deploy role ARN and `eu-west-1` as GitHub Actions variables; store `SEC_EDGAR_USER_AGENT` as a GitHub secret. Do not add `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`.
- [X] T007 Create `.github/workflows/demo-cd.yml` with **only** `on.workflow_dispatch`, inputs `action` (`create`|`destroy`), `permissions.id-token: write`, and OIDC via `aws-actions/configure-aws-credentials`. Do not trigger on `push`. Leave `.github/workflows/ci.yml` tests-only.
- [X] T008 In `.github/workflows/demo-cd.yml`, fail fast when the selected ref is `main` and the live stack is missing (`Dockerfile` / demo apply path), with message `main does not yet contain the live stack; promote develop first`.

**Checkpoint**: A dispatch can assume the role and `terraform init` `infra/envs/demo` from a clean runner.

---

## Phase 3: User Story 1 - Create the demo stack on demand (Priority: P1) 🎯 MVP

**Goal**: Dispatch create on `develop`: apply `demo`, push the worker image, upload latest `V` 10-K only if `raw/edgar/` is empty, then prove on-ingest success.

**Independent Test**: Empty lake → one `V` filing + `demo-index-emit` `SUCCEEDED` + no schema `FileNotFoundError`. Second create skips upload.

- [X] T009 [US1] Implement the create path in `.github/workflows/demo-cd.yml`: `./scripts/package_emit_lambda.sh`, then `terraform apply` in `infra/envs/demo` (`aws_region=eu-west-1`, `lambda_package_path` to `dist/emit_lambda.zip`).
- [X] T010 [US1] After apply, build repo-root `Dockerfile`, ECR login, push `$(terraform output -raw ecr_repository_url):latest` from `.github/workflows/demo-cd.yml`. Image push must happen before ingest so the worker can run.
- [X] T011 [US1] In `.github/workflows/demo-cd.yml`, list `s3://<demo-bucket>/raw/edgar/`. If any key exists, skip ingest. If empty, install the package and run `sec-signals ingest --tickers V` only (`SEC_SIGNALS_RAW_BUCKET`, `SEC_EDGAR_USER_AGENT`). Never ingest `V,MA,PYPL,XYZ,COIN` in this workflow.
- [X] T012 [US1] When create uploaded the `V` filing, wait in `.github/workflows/demo-cd.yml` until Step Functions `demo-index-emit` is `SUCCEEDED` (fail on `FAILED` / `TIMED_OUT` / `ABORTED`) and fail if CloudWatch `/sec-signals/demo` shows `FileNotFoundError` for `signal-emission.schema.json`. If ingest was skipped, do not require a new execution.
- [X] T013 [US1] Ensure create in `.github/workflows/demo-cd.yml` never runs `terraform destroy`.

**Checkpoint**: US1 create works on `develop` without a laptop apply.

---

## Phase 4: User Story 2 - Destroy the demo stack on demand (Priority: P1)

**Goal**: A separate destroy dispatch tears down `demo` so OpenSearch is not left on.

**Independent Test**: After create, dispatch destroy; `demo-chunks` is gone.

- [X] T014 [US2] Implement the destroy path in `.github/workflows/demo-cd.yml`: `terraform destroy` in `infra/envs/demo` only. Do not apply, push, or ingest on destroy.
- [X] T015 [US2] After destroy, fail the run if OpenSearch Serverless collection `demo-chunks` still exists (AWS API check in `.github/workflows/demo-cd.yml`). Leave the state bucket and OIDC role in place.
- [X] T016 [US2] Confirm destroy is a separate dispatch from create (`action=destroy`); create and destroy are never the same run.

**Checkpoint**: Operator can turn the costly collection off from Actions.

---

## Phase 5: Polish & Cross-Cutting Concerns

- [X] T017 [P] Update `docs/phase1-e2e-aws.md` to describe the dispatch create/destroy path; keep the manual sequence as fallback.
- [X] T018 Confirm `.github/workflows/ci.yml` still has no deploy steps and still does not run on a path that starts create/destroy.
- [ ] T019 **MANUAL (Jorge)**: On `develop`, dispatch create with empty lake; record SFN execution ARN + `SUCCEEDED` + log excerpt without `signal-emission.schema.json` `FileNotFoundError`. Dispatch create again; confirm no second `V` upload. Dispatch destroy; confirm `demo-chunks` gone. Dispatch create on `main` before promotion; confirm the fail message.

---

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Immediate
- **Foundational (Phase 2)**: After Setup — **blocks** US1 and US2. T003 → T004. T005 can parallel T003. T006 after T005. T007–T008 after T004 and T006.
- **US1 (Phase 3)**: After Foundational. T009 → T010 → T011 → T012. T013 with T009.
- **US2 (Phase 4)**: After Foundational. Can follow US1 so destroy is tested on a live stack. T014 → T015 → T016.
- **Polish**: After US1 + US2. T019 is human-only.

### Parallel Opportunities

```bash
# Phase 2:
# T003 then T004 (state)
# T005 then T006 (OIDC) in parallel with T003/T004
# T007/T008 after both tracks
```

---

## Implementation Strategy

### MVP

1. T001–T002 setup
2. T003–T008 remote state + OIDC + dispatch skeleton + `main` guard
3. T009–T013 create + conditional `V` ingest + success check
4. T014–T016 destroy
5. T017–T019 docs + Jorge live proof

### Notes

- This PR (`specs/005-on-demand-demo-cd/`) must stay docs-only.
- Staging remains later.
- Do not add chat or RAGAS tasks.
