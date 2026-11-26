output "cloud_run_service_url" {
  description = "HTTPS endpoint of the deployed Concierge ADK service"
  value       = google_cloud_run_v2_service.concierge_service.uri
}

output "runtime_service_account_email" {
  description = "Least-privilege IAM service account attached to Cloud Run"
  value       = google_service_account.concierge_runtime.email
}

output "artifact_registry_repository" {
  description = "Artifact Registry Docker repository ID"
  value       = google_artifact_registry_repository.agent_repo.id
}
