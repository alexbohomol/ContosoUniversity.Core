locals {
  web_scaling = {
    max_capacity        = 10
    requests_per_second = 50
    cpu_target          = 60
    scale_out_cooldown  = 60
    scale_in_cooldown   = 300
  }

  fast_scale_out = {
    threshold_rps = 75
    critical_rps  = 100
    cooldown      = 120
  }

  # Step bounds are offsets from the alarm threshold in requests per target per minute.
  critical_request_offset = (local.fast_scale_out.critical_rps - local.fast_scale_out.threshold_rps) * 60
}

resource "aws_appautoscaling_target" "web" {
  min_capacity       = 0
  max_capacity       = local.web_scaling.max_capacity
  resource_id        = "service/${aws_ecs_cluster.cluster.name}/${aws_ecs_service.web_service.name}"
  scalable_dimension = "ecs:service:DesiredCount"
  service_namespace  = "ecs"

  suspended_state {
    dynamic_scaling_in_suspended  = true
    dynamic_scaling_out_suspended = true
    scheduled_scaling_suspended   = true
  }

  lifecycle {
    # Run and Stop own the minimum and suspension after provisioning.
    ignore_changes = [min_capacity, suspended_state]
  }
}

resource "aws_appautoscaling_policy" "web_requests" {
  name               = "${var.app_name}-web-requests"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.web.resource_id
  scalable_dimension = aws_appautoscaling_target.web.scalable_dimension
  service_namespace  = aws_appautoscaling_target.web.service_namespace

  target_tracking_scaling_policy_configuration {
    # ALB target tracking measures requests per target over one minute.
    target_value       = local.web_scaling.requests_per_second * 60
    scale_out_cooldown = local.web_scaling.scale_out_cooldown
    scale_in_cooldown  = local.web_scaling.scale_in_cooldown

    predefined_metric_specification {
      predefined_metric_type = "ALBRequestCountPerTarget"
      resource_label         = "${aws_lb.web_alb.arn_suffix}/${aws_lb_target_group.web_tg.arn_suffix}"
    }
  }
}

resource "aws_appautoscaling_policy" "web_cpu" {
  name               = "${var.app_name}-web-cpu"
  policy_type        = "TargetTrackingScaling"
  resource_id        = aws_appautoscaling_target.web.resource_id
  scalable_dimension = aws_appautoscaling_target.web.scalable_dimension
  service_namespace  = aws_appautoscaling_target.web.service_namespace

  target_tracking_scaling_policy_configuration {
    target_value       = local.web_scaling.cpu_target
    scale_out_cooldown = local.web_scaling.scale_out_cooldown
    scale_in_cooldown  = local.web_scaling.scale_in_cooldown

    predefined_metric_specification {
      predefined_metric_type = "ECSServiceAverageCPUUtilization"
    }
  }
}

resource "aws_appautoscaling_policy" "web_fast_scale_out" {
  name               = "${var.app_name}-web-fast-scale-out"
  policy_type        = "StepScaling"
  resource_id        = aws_appautoscaling_target.web.resource_id
  scalable_dimension = aws_appautoscaling_target.web.scalable_dimension
  service_namespace  = aws_appautoscaling_target.web.service_namespace

  step_scaling_policy_configuration {
    adjustment_type          = "PercentChangeInCapacity"
    min_adjustment_magnitude = 1
    metric_aggregation_type  = "Average"
    cooldown                 = local.fast_scale_out.cooldown

    step_adjustment {
      metric_interval_lower_bound = 0
      metric_interval_upper_bound = local.critical_request_offset
      scaling_adjustment          = 50
    }

    step_adjustment {
      metric_interval_lower_bound = local.critical_request_offset
      scaling_adjustment          = 100
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "web_fast_scale_out" {
  alarm_name          = "${var.app_name}-web-fast-scale-out"
  alarm_description   = "Scale out the web service on a single minute of elevated requests per target."
  namespace           = "AWS/ApplicationELB"
  metric_name         = "RequestCountPerTarget"
  statistic           = "Sum"
  period              = 60
  evaluation_periods  = 1
  datapoints_to_alarm = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  threshold           = local.fast_scale_out.threshold_rps * 60
  treat_missing_data  = "notBreaching"

  dimensions = {
    LoadBalancer = aws_lb.web_alb.arn_suffix
    TargetGroup  = aws_lb_target_group.web_tg.arn_suffix
  }

  alarm_actions = [aws_appautoscaling_policy.web_fast_scale_out.arn]
}
