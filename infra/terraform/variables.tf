variable "region" {
  type    = string
  default = "af-south-1" # Cape Town: closest AWS region to Mauritius (must be enabled in your account)
}
variable "github_repo" {
  type        = string
  description = "GitHub repo allowed to deploy, e.g. troublemutuva/demand-forecasting-mlops"
}
variable "allowed_cidr" {
  type        = string
  description = "CIDR allowed to reach the API (8000) and Grafana (3000), e.g. your IP/32"
}
variable "instance_type" {
  type    = string
  default = "t3.small"
}
variable "create_oidc_provider" {
  type        = bool
  default     = true
  description = "Set false if the GitHub OIDC provider already exists in the account"
}
