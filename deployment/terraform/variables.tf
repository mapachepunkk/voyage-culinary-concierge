variable "project_id" {
  description = "Target Google Cloud Project ID (supply at deploy time; never hardcode)"
  type        = string
  default     = "synthetic-demo-project-id"
}

variable "region" {
  description = "Primary GCP deployment region"
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Cloud Run service name"
  type        = string
  default     = "voyage-culinary-concierge"
}

variable "artifact_repo_name" {
  description = "Artifact Registry Docker repository ID"
  type        = string
  default     = "concierge-agents"
}

variable "container_image" {
  description = "Fully qualified container image URI"
  type        = string
  default     = "us-central1-docker.pkg.dev/synthetic-demo-project-id/concierge-agents/voyage-culinary-concierge:latest"
}

variable "environment" {
  description = "Deployment environment tag"
  type        = string
  default     = "production"
}

variable "min_instances" {
  description = "Minimum warm Cloud Run instances"
  type        = number
  default     = 0
}

variable "max_instances" {
  description = "Maximum Cloud Run auto-scaling instances"
  type        = number
  default     = 5
}
