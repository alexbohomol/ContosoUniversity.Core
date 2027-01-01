# Contributing to Contoso University

Use the issue number to connect the branch and pull request. Use the PR title to describe the overall change and each commit subject to describe one step a reviewer can check independently.

## Issues

Start most feature work, bug fixes, and maintenance tasks with a GitHub issue. Describe the problem, the expected outcome, and how to verify it. For bugs, include steps to reproduce the behavior. This helps maintainers triage the work and gives another contributor or AI agent enough context to pick it up.

Keep issue titles **under five words when possible**, with a **maximum of six**. Prefer familiar abbreviations such as CI, ECS, or API when they keep the title clear. Examples include `Fix ECS health checks` and `Update CI dependencies`.

**For AI agents:** Check for an existing issue first. If none covers the work, suggest creating one and offer three or four possible titles. Invite the user to choose one or enter a custom title. Wait for their choice before creating the issue.

## Branches

Create branches from `main` unless the requester explicitly specifies a different base branch.

Name the branch `<issue-number>-<short-description>`. After the issue number, aim for **three words or fewer** and use **four at most**. Use lowercase words separated by hyphens. Omit `#` and prefixes such as `issue-` or `feature/`.

Examples include `302-cleanup-ebt`, `284-instructors-system-tests`, and `258-convert-solutions-to-slnx`.

**For AI agents:** Before creating a branch, suggest three or four complete branch names that follow these conventions. Invite the user to choose one or enter a custom name. Wait for their choice before creating the branch.

## Commits

Write an imperative commit subject. Aim for **six words or fewer** and use **eight at most**. Prefer familiar abbreviations such as AWS, RDS, or CI when they keep the subject clear. Leave out issue and PR numbers.

Keep related code and tests together when they prove the same behavior.

**Split by logical step** when the work has distinct outcomes. Within a single scope, omit the repeated scope prefix. These examples adapt the commit subjects from [PR #304](https://github.com/alexbohomol/ContosoUniversity.Core/pull/304).

```text
Remove the retired qa-aws-ebt Terraform environment
Remove unused Beanstalk and RDS modules
Upgrade Terraform to 1.17.3
Upgrade AWS provider to 6.75.0
Format Terraform networking outputs
```

**Split by location** when the same change applies independently to several implementations or projects. In a `CONTOSO` PR, use `MNLTH:` and `MSVC:` to distinguish parallel changes. Reserve `CONTOSO:` for a shared step. For example, [PR #259](https://github.com/alexbohomol/ContosoUniversity.Core/pull/259) converted the solutions separately.

```text
MNLTH: Convert the solution to SLNX
MSVC: Convert the solution to SLNX
```

Before pushing, read the branch name and commit subjects together. Each subject should make clear what changed or where it changed, without requiring the reviewer to open the diff.

## Pull requests

Target `main` and use `<SCOPE>: <imperative summary> (#<issue-number>)` for the title.

Keep the summary **under five words when possible**, with a **maximum of six**. Exclude the scope prefix and issue reference from the count. Prefer familiar abbreviations when they improve clarity. Reuse the issue title as the summary if it describes the change accurately. For example, `Fix ECS health checks` becomes `MNLTH: Fix ECS health checks (#<issue-number>)`.

Choose the scope based on what the change affects, including any workflows or infrastructure outside the application directory.

| Scope | Use for | Example title |
| --- | --- | --- |
| `MNLTH` | The [monolith](apps/monolith/), including its ECS deployment | `MNLTH: Remove qa-aws-ebt environment (#302)` |
| `MSVC` | The [microservices implementation](apps/mservices/) only | `MSVC: Update Courses API checks (#<issue-number>)` |
| `CONTOSO` | Both implementations or shared repository work, such as tooling and contributor guidance | `CONTOSO: Convert solutions to SLNX (#258)` |

Use the **issue number** in the title. GitHub assigns the PR its own number. For example, [PR #304](https://github.com/alexbohomol/ContosoUniversity.Core/pull/304) used `(#302)` for [issue #302](https://github.com/alexbohomol/ContosoUniversity.Core/issues/302).

In the description, explain what changed and how you verified it. Use `Closes #302` when the PR completes that issue or `Related to #302` when work remains.
