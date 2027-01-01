terraform {
  backend "s3" {
    bucket       = "fintech-sec-rag-tfstate-084032333730"
    key          = "demo/terraform.tfstate"
    region       = "eu-west-1"
    encrypt      = true
    use_lockfile = true
  }
}
