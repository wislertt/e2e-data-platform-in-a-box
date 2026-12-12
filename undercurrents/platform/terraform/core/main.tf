terraform {
  required_version = ">= 1.10"

  # bucket, endpoint and credentials come from bake at init; locking uses a conditional PUT of a .tflock object
  backend "s3" {
    key                         = "core/terraform.tfstate"
    region                      = "us-east-1"
    use_path_style              = true
    use_lockfile                = true
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_metadata_api_check     = true
    skip_s3_checksum            = true
  }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
    postgresql = {
      source  = "cyrilgdn/postgresql"
      version = "~> 1.25"
    }
  }
}

provider "aws" {
  region                      = "us-east-1"
  s3_use_path_style           = true
  skip_credentials_validation = true
  skip_region_validation      = true
  skip_requesting_account_id  = true
  skip_metadata_api_check     = true

  endpoints {
    s3 = var.s3_endpoint
  }
}

provider "postgresql" {
  host      = var.postgres_host
  port      = var.postgres_port
  username  = "postgres"
  password  = var.postgres_password
  sslmode   = "disable"
  superuser = true
}

resource "aws_s3_bucket" "this" {
  for_each = toset(var.buckets)
  bucket   = each.value
}

resource "postgresql_role" "polaris" {
  name     = "sa_polaris"
  login    = true
  password = var.polaris_db_password
}

resource "postgresql_database" "polaris" {
  name  = "polaris"
  owner = postgresql_role.polaris.name
}

# Polaris 1.9.1 connects with currentSchema=POLARIS_SCHEMA but does not create it
resource "postgresql_schema" "polaris" {
  name     = "polaris_schema"
  database = postgresql_database.polaris.name
  owner    = postgresql_role.polaris.name
}
