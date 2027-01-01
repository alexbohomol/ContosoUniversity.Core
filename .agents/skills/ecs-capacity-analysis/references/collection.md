# Reconstruct the experiment

## Source identity and k6

- When reports are linked from GitHub, fetch each relevant issue or PR and its comments, match exact comment ID and repository, and follow referenced reports. Retain the original link per run. Match windows to actual traffic and preserve any padding. Deduplicate reposts. Never use comment creation time as the test start.
- Inspect the tested revision's k6 entrypoint, imported functions, effective options, target selection, connection reuse, redirects, parsing, checks, sleeps, retries, thresholds and timeouts. Confirm open versus closed workload, stages, route weights and request count per iteration. Distinguish configured VUs, observed VUs and ramp estimates. Account for aborted runs and interrupted iterations. A check failure and an HTTP failure are different units.
- Record durations, planned and achieved traffic, iterations and drops, total and failed requests with exact fractions, latency percentiles and timeout evidence. Weight pooled failure rates by request counts. Never average percentiles. Check client and server totals for route, time and completion differences.
- Trace the actual serving process, SQL client and runtime instrumentation, export intervals, health checks, shared dependencies, deployment definitions, autoscaling and ALB configuration. Establish resource allocations and whether one process really represents one task. Use revisions effective during each run where available.

## Grafana Cloud

Inspect dashboard summary, panel queries, variables, layout and datasource UID. Discover actual metric names, label sets, units and histogram bounds in the historical window. Query the selected environment and service only. Use 15 s evaluation steps for a 15 s export cadence, with 1 min trends and last-two-sample rates over 45 s. Adapt to measured cadence. Retrieve source timestamps with timestamp(metric). Split truncated results by range or instance, deduplicate boundaries and record gaps. Count processes serving MVC traffic separately from visible series and ECS desired/running counts.

Examples use illustrative OpenTelemetry metric names and a job placeholder. Substitute discovered selectors and window sizes. Compute rates per series before summing. Recompute fleet percentiles from buckets with instance removed from grouping.

```promql
sum by(instance)(irate(http_server_request_duration_seconds_count{job="<discovered-job>",mvc_controller!=""}[45s]))
histogram_quantile(0.95,sum by(instance,le)(irate(http_server_request_duration_seconds_bucket{job="<discovered-job>",mvc_controller!=""}[45s])))
sum by(instance)(rate(dotnet_process_cpu_time_seconds_total{job="<discovered-job>"}[1m]))
histogram_quantile(0.95,sum by(instance,le)(irate(db_client_operation_duration_seconds_bucket{job="<discovered-job>",db_system_name="microsoft.sql_server"}[45s])))
```

- Fetch corresponding duration sums and counts for HTTP and SQL, active HTTP, CPU, memory, failures and per-route rates. Normalize CPU by allocated vCPUs only once. For SQL also group by a safe common query summary, never literal parameter values.
- Capture kestrel_active_connections, kestrel_queued_connections, connection duration count and buckets. Inspect dotnet_thread_pool_thread_count_total and queue_length_total as gauges despite suffix. Difference work_item_count_total, GC pause seconds, collections by generation, heap allocation bytes, JIT compilation seconds, methods and IL bytes using measured intervals. Reject reset or missing differences. Include earlier and later windows to distinguish cold starts from fleet incidents.
- Export full dashboard PNGs with get_panel_image, exact run range, same interval and variables. For Grafana TabsLayout try dtab in variables with the discovered tab slug, e.g. {"var-interval":"1m","dtab":"net"}. Cover Overview, Connections, Process, .Net and Database per run when present. Use full height for long tabs. Inspect every preview for the correct active tab, dates, legends and clipping. Never silently reuse Overview or fabricate a missing screenshot.

## AWS Core

Discover region, account scope, cluster, service, task family and target group from code and live evidence. Query CloudTrail LookupEvents with bounded UTC windows around the runs, including intervening idle periods. Inspect the decoded CloudTrailEvent and serviceEventDetails. Retain eventTime and successful calls only for the timeline.

- UpdateService gives caller, desired, pending and running counts. Its response service.events may contain earlier task starts, stops, registrations, draining and steady-state messages. Later UpdateService responses can recover a previous wave's missing steady timestamp. Deduplicate by event ID and service timestamp/message. Verify task revision and service, exclude unrelated deployments and manual shutdown.
- Match TaskCreated, network interface creation, log streams, RegisterTargets and DeregisterTargets through task, attachment, target group, IP and AZ where available. Keep registration batches separate under one desired-count change. Do not equate API times to first healthy checks. Use actual start/health events if retained. Record uncertain cohort matching explicitly.
- Retrieve RegisterScalableTarget, policy puts/deletes, alarms and suspended-state history effective at test time. Include limits, targets, aggregation, periods, datapoints to alarm, cooldown and scaling caller. Inspect scaling activities and alarm transitions before naming a trigger. Check retention and pagination. No historical match does not prove absence.
- Query CloudWatch GetMetricData for both web and database AWS/ECS CPUUtilization and MemoryUtilization using ClusterName and ServiceName. Keep Average and Maximum separately. Use the finest retained period and mark period starts. Where available include ALB RequestCountPerTarget, HealthyHostCount, TargetResponseTime, target errors, connection errors, SQL waits, I/O, locking and execution metrics. Do not assign an aggregated maximum to a particular second.
