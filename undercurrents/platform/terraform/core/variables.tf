variable "buckets" {
  description = "Every bucket except the state bucket, which bake creates before init."
  type        = list(string)
}

variable "s3_endpoint" {
  description = "The object store's S3 endpoint."
  type        = string
}

variable "postgres_host" {
  description = "Host of Polaris's Postgres."
  type        = string
}

variable "postgres_port" {
  description = "Port of Polaris's Postgres."
  type        = number
}

variable "postgres_password" {
  description = "Password of the Postgres superuser."
  type        = string
  sensitive   = true
}

variable "polaris_db_password" {
  description = "Password of the sa_polaris role."
  type        = string
  sensitive   = true
}
