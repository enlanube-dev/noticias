module "pipeline" {
  source = "../../modules/pipeline"

  name                  = local.name
  workload_role_path    = local.workload_role_path
  workload_boundary_arn = local.workload_boundary_arn
  placeholder_dir       = "${path.root}/.build"
  alert_email           = var.alert_email
  summarize_enabled     = var.summarize_enabled
}
