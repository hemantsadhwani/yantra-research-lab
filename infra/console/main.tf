# The console: one address for the page and its service (ADR-0018 to 0020).
#
#   browser -> CloudFront -+- /*                       -> S3 (private; strict CSP; app paths get index.html)
#                          +- /api/*                   -> Lambda function URL, streaming (yantra-<env>-api)
#                          +- /data/track_record.json  -> the live site, where a daily job writes it
#                                Lambda -> Bedrock (Gemma 3 12B, DeepSeek V3.2; Mumbai)
#                                       -> DynamoDB (hidden markets, looks, openings, the day's spend)
#
# Everything is billed by use. Nothing runs when nobody asks. It shares nothing with the track-record
# stack or the trading system: `terraform destroy` here removes only the console.
#
# environment=prod makes the service only; infra/track_record gives it the public address. Prod has its own
# state and its own data folder, so the two can never be mixed up:
#   export TF_DATA_DIR=.terraform/prod
#   terraform -chdir=infra/console init -backend-config="bucket=<state bucket>" -backend-config="key=yantra/prod/console.tfstate"
#   terraform -chdir=infra/console apply -var environment=prod
#   terraform -chdir=infra/track_record apply                        # only when the service address or secret changed
#   bash infra/console/publish.sh prod
#
#   python infra/console/package.py                                  # the Lambda zip
#   terraform -chdir=infra/console init -backend-config="bucket=<state bucket>" -backend-config="key=yantra/dev/console.tfstate"
#   terraform -chdir=infra/console apply
#   bash infra/console/publish.sh                                    # the page
terraform {
  required_version = ">= 1.11"
  backend "s3" {
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true
  }
  required_providers {
    aws    = { source = "hashicorp/aws", version = "~> 6.28" }
    random = { source = "hashicorp/random", version = "~> 3.6" }
  }
}

provider "aws" {
  region  = var.region
  profile = var.aws_profile == "" ? null : var.aws_profile
  default_tags {
    tags = { project = "agentic", app = "yantra", stack = "console", environment = var.environment, managed_by = "terraform" }
  }
}

data "aws_caller_identity" "this" {}

locals {
  name        = "yantra-${var.environment}"
  own_address = var.environment == "dev" ? 1 : 0
}

# CloudFront sends this with every service request; the service refuses a request without it.
resource "random_password" "origin" {
  length  = 40
  special = false
}
