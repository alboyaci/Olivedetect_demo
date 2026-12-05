variable "subscription_id" {
  description = "Azure subscription to deploy into."
  type        = string
}

variable "location" {
  description = "Azure region."
  type        = string
  default     = "westeurope"
}

variable "project" {
  description = "Short name used in resource names."
  type        = string
  default     = "olivedetect"
}

variable "github_repository" {
  description = "GitHub repo allowed to deploy, as owner/name."
  type        = string
  default     = "alboyaci/Olivedetect_demo"
}

variable "github_environment" {
  description = "GitHub Actions environment that runs the deploy job."
  type        = string
  default     = "production"
}

variable "container_image" {
  description = "Image for the first deployment. Later revisions are set by the Deploy workflow."
  type        = string
  default     = "ghcr.io/alboyaci/olivedetect_demo:latest"
}
