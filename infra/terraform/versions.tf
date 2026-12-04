# Create the state bucket before terraform init:
# aws s3api create-bucket --bucket canchaya-terraform-state-<ACCOUNT_ID> --region us-east-1
terraform {
  required_version = ">= 1.10.0"

  backend "s3" {
    bucket       = "REPLACE_WITH_UNIQUE_CANCHAYA_STATE_BUCKET"
    key          = "canchaya/terraform.tfstate"
    region       = "us-east-1"
    encrypt      = true
    use_lockfile = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }

    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = local.common_tags
  }
}
