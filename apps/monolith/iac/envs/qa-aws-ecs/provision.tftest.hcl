mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = { names = ["eu-central-1a", "eu-central-1b"] }
  }
}

variables {
  environment                = "qa-aws-ecs"
  db_username                = "sa"
  db_password                = "unused"
  db_init_script             = "db-init.sql"
  local_ip                   = "NOT_USED"
  route53_zone_id            = "unused"
  acm_certificate_arn        = "arn:aws:acm:eu-central-1:000000000000:certificate/00000000-0000-0000-0000-000000000000"
  otel_exporter_otlp_headers = "unused"
}

run "provision_keeps_services_stopped" {
  command = plan

  assert {
    condition     = aws_ecs_service.web_service.desired_count == 0 && aws_ecs_service.mssql_service.desired_count == 0
    error_message = "Only Run should start web and SQL Server tasks."
  }
}

run "provision_keeps_services_autoscaling_suspended" {
  command = plan

  assert {
    condition = (
      aws_appautoscaling_target.web.min_capacity == 0 &&
      aws_appautoscaling_target.web.suspended_state[0].dynamic_scaling_in_suspended &&
      aws_appautoscaling_target.web.suspended_state[0].dynamic_scaling_out_suspended &&
      aws_appautoscaling_target.web.suspended_state[0].scheduled_scaling_suspended
    )
    error_message = "Web autoscaling must stay suspended at zero until Run."
  }
}
