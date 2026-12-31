# Feature Specification: On-Demand Demo CD

**Feature Branch**: `cursor/on-demand-demo-cd-a4b6`

**Created**: 2026-12-31

**Status**: Draft

**Input**: On-demand continuous delivery for the existing `demo` stack. Operator starts create or destroy from GitHub Actions (`workflow_dispatch`), not on every push. Staging, chat, and RAGAS are out of scope.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Create the demo stack on demand (Priority: P1)

A demo operator starts a create run and chooses source branch `develop` or `main`. The run brings up the existing `demo` environment, publishes the worker image, and, only when the raw filing lake has no objects, uploads the latest Visa (`V`) 10-K so the existing on-ingest path starts. Indexing and signal emission start from that lake upload. The operator does not re-run the five-ticker ingest.

**Why this priority**: Without a create button, interview demos still depend on a laptop `terraform apply`, image push, and ingest.

**Independent Test**: Start create on `develop` with an empty lake. Confirm the `demo` stack is up, one `V` filing is in the lake, and the success check below passes. Start create again: the filing is not uploaded a second time.

**Acceptance Scenarios**:

1. **Given** create is started on `develop` and the raw lake is empty, **When** the run finishes, **Then** the `demo` environment exists, the worker image is published, and the latest `V` 10-K is in the lake.
2. **Given** that `V` filing is already in the lake, **When** create runs, **Then** the filing is not uploaded again and the other four demo tickers are not ingested.
3. **Given** create is started on `main`, **When** the live stack is not on `main`, **Then** the run fails with a clear message that `main` does not yet contain the live stack.
4. **Given** create uploaded the `V` filing, **When** the on-ingest path finishes, **Then** Step Functions `demo-index-emit` is `SUCCEEDED` and logs do not show `FileNotFoundError` for `signal-emission.schema.json`.

---

### User Story 2 - Destroy the demo stack on demand (Priority: P1)

A demo operator starts a separate destroy run so the `demo` stack is torn down and OpenSearch is not left running (and billing) after the demo.

**Why this priority**: The demo OpenSearch collection is always-on. Leaving it up is the main idle cost.

**Independent Test**: After a successful create, start destroy. Confirm `demo` resources are gone, including the OpenSearch collection. Confirm destroy is a different run from create.

**Acceptance Scenarios**:

1. **Given** the `demo` stack is up, **When** destroy runs to completion, **Then** the `demo` stack is gone and OpenSearch is not left running.
2. **Given** a create run, **When** the operator wants teardown, **Then** they start a separate destroy run; create does not destroy in the same run.

---

### Edge Cases

- Raw lake already has the latest `V` 10-K: skip upload; do not ingest `MA`, `PYPL`, `XYZ`, or `COIN`.
- Raw lake is empty: upload only the latest `V` 10-K; that upload is ingest. Indexing and emission start from the lake event.
- Create on `main` before `develop` is promoted: fail; do not half-apply.
- Destroy when the stack is already down: succeed (idempotent teardown) or fail clearly without creating resources.
- Push to any branch: CI tests may run; create/destroy do not start.
- Concurrent create and destroy: one run at a time against `demo` state; the second waits or fails without corrupting state.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: Operators MUST start create and destroy only by explicit launch (`workflow_dispatch`). A push MUST NOT start create or destroy.
- **FR-002**: Create and destroy MUST be separate runs. Destroy MUST NOT run in the same run as create. The launch surface MAY be two workflows or one workflow with an action input (`create` | `destroy`).
- **FR-003**: The operator MUST choose the source branch at launch: `develop` or `main`.
- **FR-004**: A create launched from `main` MUST fail until `main` contains the live stack (`develop` promoted). The failure MUST say that `main` does not yet contain the live stack.
- **FR-005**: Create MUST apply the existing Terraform environment `demo`, then build and push the worker image.
- **FR-006**: After apply and image push, if the raw filing lake is empty, create MUST upload the latest `V` 10-K so the existing on-ingest path runs. If that filing is already in the lake, create MUST NOT re-upload it.
- **FR-007**: Ingest for this feature means uploading a 10-K to the lake. Indexing and emission MUST start from that lake event. Create MUST NOT re-run ingest for all five demo tickers.
- **FR-008**: GitHub Actions MUST reach AWS with short-lived OIDC credentials, not long-lived access keys. The demo runtime MUST stay on AWS.
- **FR-009**: Before GitHub-hosted create/destroy can manage `demo`, Terraform state MUST live in a remote S3 backend. Local state is not usable from ephemeral runners.
- **FR-010**: Destroy MUST tear down the `demo` stack, including OpenSearch, so the collection is not left on.
- **FR-011**: When create uploads the `V` filing, success MUST mean Step Functions `demo-index-emit` reaches `SUCCEEDED` and logs do not show `FileNotFoundError` for `signal-emission.schema.json`.

### Key Entities

- **Demo environment**: The existing Terraform `demo` stack (lake, worker, on-ingest orchestration, OpenSearch).
- **Create run / destroy run**: Two operator-launched CD actions, never combined in one run.
- **Raw `V` filing**: Latest Visa 10-K (or 10-K/A) object in the lake; presence means skip re-upload.
- **On-ingest execution**: The existing Step Functions run `demo-index-emit` started by a new lake object.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: An operator can create or destroy `demo` from GitHub Actions without a local Terraform or Docker session.
- **SC-002**: Zero create or destroy runs start from a push; each run is an explicit launch.
- **SC-003**: After create with an empty lake, exactly one new raw filing is present: the latest `V` 10-K. The other four demo tickers are not ingested by this run.
- **SC-004**: A second create does not add another copy of that `V` filing.
- **SC-005**: After that upload, `demo-index-emit` reaches `SUCCEEDED`, and worker logs do not contain `FileNotFoundError` for `signal-emission.schema.json`.
- **SC-006**: After destroy, the `demo` OpenSearch collection is gone.
- **SC-007**: A `main` create fails with the live-stack-missing message until `develop` is promoted.

## Out of scope

- Staging (or any second environment) — later.
- Chat and RAGAS.
- Automatic deploy on push.
- Long-lived AWS access keys in GitHub.
- Re-ingesting the five-ticker universe as the CD smoke path.
- Changing the hermetic signal contract or the on-ingest pipeline design.

## Assumptions

- Feature number `005` skips `003` and `004`, which are reserved by open chat/RAGAS spec PRs. `develop` currently has `001` and `002` only.
- Launch UI: one `workflow_dispatch` workflow with inputs `action` (`create`|`destroy`) is enough; two workflows would also satisfy FR-002. Plan picks one workflow.
- “Lake is empty” means no objects under the raw filing prefix `raw/edgar/`. If any raw filing is already there, skip the `V` upload.
- Existing `sec-signals ingest --tickers V` is the intended upload helper; CD must not call the five-ticker list from the e2e doc.
- Remote state bucket is separate from the `demo` lake so destroy cannot delete Terraform state.
- GitHub’s Actions UI shows `workflow_dispatch` after the workflow file is on the default branch (`main`). Until then, dispatch can still target `develop` via CLI/API. Landing the workflow file on `main` is not the same as promoting the live stack.
- Spec 002 schema packaging (T008/T009) is already on `develop`; the success check is the live proof of that packaging plus a working worker image.
- This Spec Kit PR writes docs only. Workflow, backend, and OIDC land in a later implementation change.
