# Contoso University — Monolith

This directory contains the modular monolith implementation of Contoso University.

It is a single deployable ASP.NET Core MVC application, but the code is split into application, domain, data infrastructure, and feature-oriented read/write data-access projects. The implementation is useful for practicing modular monolith design, EF Core data access, validation, MediatR-based application workflows, integration testing, observability, Docker-based local environments, and AWS ECS/Fargate deployment automation.

## Solution layout

```text
apps/monolith
├── ContosoUniversity.slnx
├── docker-compose.yml
├── docker-compose.override.yml
├── iac
│   ├── bootstrap
│   ├── envs
│   │   └── qa-aws-ecs
│   └── modules
│       └── networking
├── src
│   ├── ContosoUniversity.Mvc
│   ├── ContosoUniversity.Application
│   ├── ContosoUniversity.Domain
│   ├── ContosoUniversity.Data
│   ├── ContosoUniversity.Data.Courses.Reads
│   ├── ContosoUniversity.Data.Courses.Writes
│   ├── ContosoUniversity.Data.Departments.Reads
│   ├── ContosoUniversity.Data.Departments.Writes
│   ├── ContosoUniversity.Data.Students.Reads
│   ├── ContosoUniversity.Data.Students.Writes
│   └── ContosoUniversity.SharedKernel
└── test
    ├── unit
    ├── integration
    ├── e2e
    └── system
```
> [!IMPORTANT]
> This diagram should be updated in case any changes in directory structure take place

## Architecture overview

The monolith has one web entry point: `ContosoUniversity.Mvc`.

Internally, the solution is organized into several layers:

- `ContosoUniversity.Mvc` — ASP.NET Core MVC application with controllers, views, view models, filters, exception handling, health endpoints, and Docker packaging.
- `ContosoUniversity.Application` — application-level contracts, commands, queries, MediatR handlers, and validation behavior.
- `ContosoUniversity.Domain` — domain entities and domain behavior for courses, departments, instructors, students, enrollments, and related concepts.
- `ContosoUniversity.Data` — shared EF Core / SQL Server infrastructure and connection string composition.
- `ContosoUniversity.Data.*.Reads` — read-side data access modules.
- `ContosoUniversity.Data.*.Writes` — write-side data access modules.

The MVC application registers all data modules in the same process. Controllers use MediatR commands/queries and repositories to execute application workflows.

## Runtime dependencies

The local Docker Compose environment contains:

- `web` — the MVC application.
- `web-health` — a separate container that checks `http://web:80/health/readiness` with curl. Compose and the browser test fixtures wait for this service to receive HTTP 200.
- `mssql` — SQL Server container.
- `mssql-migrator` — database initialization / migration container built from the repository `database` directory.
- `aspire-dashboard` — .NET Aspire dashboard used as an OTLP endpoint in the local compose setup.

The web container depends on a healthy SQL Server container and a successfully completed migrator container before starting.

## Configuration

The MVC application uses named connection strings for read/write access by domain area:

```text
Courses-RO
Courses-RW
Students-RO
Students-RW
Departments-RO
Departments-RW
```

Common SQL Server options are composed through the `SqlConnectionStringBuilder` configuration section. In Docker Compose, `SqlConnectionStringBuilder__DataSource` is overridden to point to the `mssql` service.

The application exposes health endpoints:

```text
/health/readiness
/health/liveness
```

## Local setup

### Prerequisites

- .NET 11 SDK (11.0.100 or later in the 11.0 SDK series).
- Docker with Docker Compose support.
- PowerShell (`pwsh`) for Playwright browser installation in the acceptance and system test projects.
- Local developer HTTPS certificate tooling if HTTPS container access is needed.

Implementation-wide settings are defined in [.editorconfig](.editorconfig) and [Directory.Build.props](Directory.Build.props). The former owns formatting and analyzer conventions; the latter sets the target framework and enforces code style and analyzer warnings during builds.

### Prepare a development certificate

The Dockerfile expects a certificate file at:

```text
apps/monolith/src/ContosoUniversity.Mvc/cert.pfx
```

Generate it with `dotnet dev-certs` from the MVC project directory. Use the same certificate password as the one configured for the local Docker Compose environment, or change the compose environment variable accordingly.

```bash
cd apps/monolith/src/ContosoUniversity.Mvc
```
```bash
dotnet dev-certs https -ep cert.pfx -p Test1234!
```

`Test1234!` is an intentionally public, disposable password for this repository's local development certificate and isolated CI/test environments. It is committed so the generated PFX matches the password in `docker-compose.override.yml`; it is not a secret or a credential for shared infrastructure. It may be used as shown for this local/CI fixture, but must never be reused for QA, production, personal certificates, or external services.

### Start the local environment

Before building the `web-monolith` image, verify that `src/ContosoUniversity.Mvc/cert.pfx` exists. If it is missing, generate it with the command in [Prepare a development certificate](#prepare-a-development-certificate).

From `apps/monolith`:

```bash
docker compose up --build --wait
```

The compose override maps the MVC application to:

```text
http://localhost:10000
https://localhost:10001
```

SQL Server is exposed on the host as:

```text
localhost,1477
```

### Stop the local environment

```bash
docker compose down
```

To remove volumes as well:

```bash
docker compose down -v
```

## Running tests

All tests use the project-scoped commands below. Before running a test project, select its [test infrastructure profile](../../.agents/skills/testing/SKILL.md#test-infrastructure-profiles): unit tests need no Docker, Testcontainers-based integration tests need the Docker daemon but not Compose preparation, and Compose-owning acceptance/e2e or system tests require the full cleanup, certificate, image-build, test, and final-cleanup lifecycle.

From `apps/monolith`, enter the directory that contains the selected test project's `.csproj` and run the complete project-scoped sequence:

```bash
cd path/to/TestProject
dotnet restore
dotnet build --no-restore
```

For the acceptance and system test projects, install Playwright browsers after building. Run this command from the test project directory.

```bash
pwsh bin/Debug/net11.0/playwright.ps1 install --with-deps
```

Run the selected test project from the same directory.

```bash
dotnet test --no-build
```

Do not run `dotnet test` at solution scope. Test projects can execute in parallel and compete for the same Docker Compose resources. When broader verification is needed, run the relevant unit, integration, e2e, and system projects sequentially from their respective directories.

Integration tests use ASP.NET Core test infrastructure and SQL Server test containers. Acceptance tests use Playwright, NUnit, Reqnroll, and Docker-based infrastructure.

## Troubleshooting

See the shared [Docker, HTTPS certificate, SQL Server, and Playwright troubleshooting guide](../../README.md#troubleshooting).

## CI

The monolith PR-check workflow builds the solution, runs unit tests, validates whitespace/style/analyzer formatting with `dotnet format`, and runs integration tests.

The workflow is scoped to changes under:

```text
apps/monolith/**
database/**
.github/**
```

## Deployment

The monolith includes an AWS ECS/Fargate QA deployment path.

### Artifact workflow

The GitHub Actions workflow `MNLTH / Deploy / Artifacts` builds and pushes Docker images to GitHub Container Registry:

```text
ghcr.io/alexbohomol/web-monolith
ghcr.io/alexbohomol/mssql-migrator
```

Images are tagged with a short Git commit SHA. The default branch also receives the `latest` tag.

### Infrastructure

Terraform configuration for the QA environment is located under:

```text
apps/monolith/iac/envs/qa-aws-ecs
```

It defines:

- VPC and public subnets through the `networking` module.
- ECS cluster.
- ECS/Fargate task definitions for `web`, `mssql`, and `mssql-migrator`.
- ECS services for the web application and SQL Server container.
- Web service autoscaling through Application Auto Scaling.
- CloudWatch log groups.
- EFS storage for ASP.NET Core Data Protection keys.
- Cloud Map service discovery for SQL Server.
- Application Load Balancer.
- HTTP and HTTPS listeners.
- HTTP-to-HTTPS redirect.
- Route 53 alias record for the configured domain.

The ECS web service relies on the load balancer's HTTP check of `/health/readiness` on port 80. ECS ignores failed checks for the first 60 seconds after each web task starts. Check target group health when troubleshooting deployments. The web task has no container health check.

The default domain configured in Terraform is:

```text
qa-aws-ecs.mnlth.university.contoso.name
```

### Web autoscaling

Provision creates both ECS services with zero desired tasks. [Terraform](iac/envs/qa-aws-ecs/autoscaling.tf) registers the web scaling target with a minimum of zero and scaling suspended. The [Run workflow](../../.github/workflows/deploy-mnlth-qa-aws-ecs-run.yml) sets the running minimum to 4. Terraform sets the maximum to 10. Rolling deployments can temporarily run additional tasks above that desired count. Only the web service is autoscaled; SQL Server and the one-off migrator are excluded.

The [capacity analysis for #292](https://github.com/alexbohomol/ContosoUniversity.Core/issues/292#issuecomment-8131528325) found that slower new tasks reached latency recovery markers 113–158 seconds after the scaling command, compared with 50–58 seconds to ECS steady state. [ALB slow start](https://docs.aws.amazon.com/elasticloadbalancing/latest/application/edit-target-group-attributes.html#slow-start-mode) ramps traffic to new healthy targets over 120 seconds when an established healthy target is available. Initial targets joining an empty group can receive full traffic immediately.

Two target tracking policies use average load across web tasks:

- ALB requests per target: 50 requests per second, expressed as 3,000 requests per target per minute.
- ECS CPU utilization: 60%.

Either tracking policy can trigger scale-out. Only these two policies control scale-in, and both must allow it. Their scale-out and scale-in cooldowns are 60 and 300 seconds respectively.

A separate CloudWatch alarm triggers a scale-out-only step policy after one breaching minute of ALB traffic. Missing data counts as non-breaching.

| Requests per target in one minute | Average requests/s per target | Requested capacity increase |
|---|---|---|
| 3,000 to under 4,500 | 50 to under 75 | 50% |
| 4,500 or more | 75 or more | 100% |

The step policy has a 120-second cooldown and requests at least one additional task, subject to the 10-task maximum. The one-minute window excludes metric reporting, alarm processing, task startup and ALB slow start. After creation, Terraform preserves the web desired count, scaling minimum, and suspension state managed by Run, Stop, and Application Auto Scaling.

The provisioning identity needs permission to manage the additional CloudWatch alarm.

### Run workflow

The workflow `MNLTH / qa-aws-ecs / Run` is manually triggered and can:

- resolve the image tag to deploy;
- start the SQL Server ECS service;
- run the database migrator as a one-off ECS task;
- start or update the web ECS service;
- start the web service at the running minimum when stopped, or preserve its current desired count within the running bounds during updates;
- suspend web autoscaling during deployment and resume it after the service becomes stable.

The `update_web_only` mode skips SQL Server and migration. It requires a nonzero web desired count. Use a full Run after Provision or Stop.

Run requires the Terraform autoscaling target to exist. If deployment fails after scaling is suspended, scaling stays suspended; rerun Run successfully to resume it. The workflow AWS identity needs Application Auto Scaling permissions to describe and register scalable targets in addition to its existing deployment permissions. The provisioner also needs permissions to manage scaling targets and policies, and to create the ECS Application Auto Scaling service-linked role if it does not already exist.

### Stop workflow

The workflow `MNLTH / qa-aws-ecs / Stop` is manually triggered and scales down:

```text
contoso-mnlth-web-service   -> desired-count 0
contoso-mnlth-mssql-service -> desired-count 0
```

This makes the QA environment suitable for temporary use and cost control.

Stop lowers the scaling minimum to zero and suspends web autoscaling before setting the web count to zero, so the policies cannot restart it. Run and Stop share a workflow concurrency group to prevent overlapping runtime operations.

## Notes

The SQL Server deployment in this archetype is intentionally container-based and runs in ECS/Fargate. It is useful for experimentation and short-lived environments, but it should not be confused with a managed database service such as Amazon RDS.
