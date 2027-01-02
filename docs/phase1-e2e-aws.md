# Phase-1 live AWS E2E (account required)

Unit/contract tests mock AWS. The following needs a real `eu-west-1` account with credentials.

## On-demand create and destroy (GitHub Actions)

Operators start `demo-cd` with `workflow_dispatch` only. A push runs `ci` tests and does not create or destroy the stack. Each dispatch chooses `action` (`create` or `destroy`) and `branch` (`develop` or `main`). Create and destroy are separate runs. Staging, chat, and RAGAS are out of scope.

Create on `develop`: package the emit Lambda, `terraform apply` `infra/envs/demo`, build and push `demo-sec-signals-worker:latest`, then upload the latest `V` 10-K only when `raw/edgar/` is empty. That upload is ingest; indexing and emission start from the lake event. The other demo tickers are not ingested. If a filing was uploaded, success means Step Functions `demo-index-emit` is `SUCCEEDED` and CloudWatch `/sec-signals/demo` has no `FileNotFoundError` for `signal-emission.schema.json`. A second create skips the upload.

Destroy tears down `demo`, including OpenSearch collection `demo-chunks`. The Terraform state bucket and the GitHub OIDC role stay in place.

A `main` dispatch fails with `main does not yet contain the live stack; promote develop first` until `main` contains `Dockerfile` and `infra/envs/demo`.

Until `demo-cd.yml` is on the default branch (`main`), start the workflow with the CLI against `develop`:

```bash
gh workflow run demo-cd.yml --ref develop -f action=create -f branch=develop
gh workflow run demo-cd.yml --ref develop -f action=destroy -f branch=develop
```

### One-time bootstrap (Jorge)

Remote state and OIDC are prerequisites. Do not put long-lived `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` in GitHub.

```bash
# 1) State bucket (local state; not destroyed with demo)
cd infra/bootstrap/tfstate
terraform init
terraform apply -var="aws_region=eu-west-1"

# 2) Move existing demo state into the bucket (skip if demo has never been applied)
cd ../../envs/demo
terraform init -migrate-state

# 3) GitHub OIDC provider and deploy role
cd ../../bootstrap/github-oidc
terraform init
terraform apply -var="aws_region=eu-west-1"

# 4) GitHub Actions variables and the EDGAR secret
gh variable set AWS_REGION --body eu-west-1
gh variable set AWS_DEPLOY_ROLE_ARN --body "$(terraform output -raw deploy_role_arn)"
gh secret set SEC_EDGAR_USER_AGENT
```

If the account already has the GitHub OIDC provider, import it before the OIDC apply:

```bash
terraform import aws_iam_openid_connect_provider.github \
  arn:aws:iam::084032333730:oidc-provider/token.actions.githubusercontent.com
```

The manual sequence below stays available as a fallback. After the backend exists, `terraform init` in `infra/envs/demo` uses the S3 state.

## Blocked without credentials / account setup

| Step | Needs |
|------|-------|
| `terraform apply` in `infra/envs/demo` | AWS credentials + permissions for S3, AOSS, ECS/ECR, SFN, Lambda, API GW, IAM, EventBridge, Glue, Athena |
| Bedrock Converse Haiku 4.5 | Model access for `eu.anthropic.claude-haiku-4-5-20251001-v1:0` |
| Embeddings | Default local BGE in the worker image. Titan model access for `amazon.titan-embed-text-v2:0` only when `SEC_SIGNALS_EMBEDDINGS=titan` |
| `sec-signals ingest` | `SEC_EDGAR_USER_AGENT`, `SEC_SIGNALS_RAW_BUCKET`, network to `data.sec.gov` / `www.sec.gov` |
| Primary path Fargate | Docker image pushed to ECR (`docker build` + `docker push` to `ecr_repository_url`) |
| Secondary Lambda API | First apply can still use the zip/stub. Local embeddings need `Dockerfile.lambda` pushed as `:emit` and `lambda_image_uri`, because the zip cannot hold fastembed plus the BGE model under the 250 MiB unzipped limit. Callers need IAM `execute-api:Invoke` + `DEMO_API_KEY` from SSM output `demo_api_key_ssm_parameter` |
| AOSS data plane | Terraform data-access policy principals (Fargate + Lambda roles) + `aoss:APIAccessAll` |
| Athena verification | Glue table + workgroup from TF outputs |

## Deploy sequence (when credentials exist)

```bash
# 1) Package secondary Lambda (optional for first apply; stub ships by default)
./scripts/package_emit_lambda.sh

# 1b) Upload the zip before apply. Direct CreateFunction upload is capped at 50 MB.
# The state bucket already exists; the lake bucket may be created in the same apply.
aws s3 cp dist/emit_lambda.zip \
  s3://fintech-sec-rag-tfstate-084032333730/demo/lambda/emit_lambda.zip

# 2) Terraform
cd infra/envs/demo
terraform init
terraform apply -var="aws_region=eu-west-1" \
  -var="lambda_package_path=$PWD/../../../dist/emit_lambda.zip" \
  -var="lambda_s3_bucket=fintech-sec-rag-tfstate-084032333730" \
  -var="lambda_s3_key=demo/lambda/emit_lambda.zip"

# 3) Build/push Fargate image
aws ecr get-login-password --region eu-west-1 | docker login --username AWS --password-stdin "$ACCOUNT.dkr.ecr.eu-west-1.amazonaws.com"
docker build -t sec-signals-worker:0.1.0 .
docker tag sec-signals-worker:0.1.0 "$(terraform output -raw ecr_repository_url):latest"
docker push "$(terraform output -raw ecr_repository_url):latest"

# 4) Export runtime env for CLI
export AWS_REGION=eu-west-1
export SEC_SIGNALS_RAW_BUCKET="$(terraform output -raw bucket)"
export SEC_SIGNALS_AOSS_ENDPOINT="$(terraform output -raw aoss_endpoint)"
export SEC_EDGAR_USER_AGENT="YourOrg contact@example.com"

# 5) Land filings → EventBridge → SFN → Fargate
# Manual fallback may ingest the demo universe. The demo-cd workflow uploads only V.
sec-signals ingest --tickers V,MA,PYPL,XYZ,COIN

# 6) Secondary re-emit (debug/backfill only)
sec-signals emit --tickers V --persist-warehouse
```

## What CI covers without AWS

- Contract + unit tests (including mocked live-wiring factories)
- No live Bedrock / AOSS / EDGAR calls in default CI
