terraform {
  required_version = ">= 1.6.0"

  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.40"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

# Artifact Registry repository for agent container images
resource "google_artifact_registry_repository" "agent_repo" {
  location      = var.region
  repository_id = var.artifact_repo_name
  description   = "Container registry for Voyage & Culinary Concierge ADK service"
  format        = "DOCKER"
}

# Dedicated least-privilege runtime service account
resource "google_service_account" "concierge_runtime" {
  account_id   = "${var.service_name}-sa"
  display_name = "Voyage & Culinary Concierge Runtime SA"
}

# Grant Vertex AI User, Cloud Trace Agent, and Log Writer roles
resource "google_project_iam_member" "runtime_roles" {
  for_each = toset([
    "roles/aiplatform.user",
    "roles/cloudtrace.agent",
    "roles/logging.logWriter",
    "roles/monitoring.metricWriter",
  ])

  project = var.project_id
  role    = each.value
  member  = "serviceAccount:${google_service_account.concierge_runtime.email}"
}

# Cloud Run v2 Service hosting the FastAPI + ADK application
resource "google_cloud_run_v2_service" "concierge_service" {
  name     = var.service_name
  location = var.region
  ingress  = "INGRESS_TRAFFIC_ALL"

  template {
    service_account = google_service_account.concierge_runtime.email

    scaling {
      min_instance_count = var.min_instances
      max_instance_count = var.max_instances
    }

    containers {
      image = var.container_image

      ports {
        container_port = 8080
      }

      resources {
        limits = {
          cpu    = "2"
          memory = "1Gi"
        }
      }

      env {
        name  = "GOOGLE_GENAI_USE_VERTEXAI"
        value = "TRUE"
      }
      env {
        name  = "GOOGLE_CLOUD_PROJECT"
        value = var.project_id
      }
      env {
        name  = "GOOGLE_CLOUD_LOCATION"
        value = var.region
      }
      env {
        name  = "APP_ENV"
        value = var.environment
      }
      env {
        name  = "OTEL_SERVICE_NAME"
        value = var.service_name
      }

      startup_probe {
        http_get {
          path = "/readyz"
          port = 8080
        }
        initial_delay_seconds = 3
        period_seconds        = 5
        failure_threshold     = 6
      }

      liveness_probe {
        http_get {
          path = "/healthz"
          port = 8080
        }
        period_seconds = 30
      }
    }
  }

  depends_on = [google_project_iam_member.runtime_roles]
}
