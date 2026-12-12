# Holds the state lock for as long as its one resource takes to create, so a second operation can try to take it.
terraform {
  required_version = ">= 1.10"

  backend "s3" {
    key                         = "conformance/lock.tfstate"
    region                      = "us-east-1"
    use_path_style              = true
    use_lockfile                = true
    skip_credentials_validation = true
    skip_region_validation      = true
    skip_requesting_account_id  = true
    skip_metadata_api_check     = true
    skip_s3_checksum            = true
  }
}

variable "hold_seconds" {
  type = number
}

resource "terraform_data" "hold" {
  input = timestamp()

  provisioner "local-exec" {
    command = "sleep ${var.hold_seconds}"
  }
}
