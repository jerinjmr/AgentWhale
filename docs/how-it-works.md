# How AgentWhale works

You approve the plan. The seven agents share context through GitHub. Run each step yourself or let the [optional worker](automation.md) check for changes between sessions.

```mermaid
flowchart TD
    PM[Product Manager] -->|You approve stories| Arch[Architect]
    Arch -->|You merge the design| Lead[Tech Lead]
    Bug[New bug] -.->|Investigate| Lead
    Lead -->|Approved tasks| Dev[Developer]
    Dev -->|Pull request| Review[Code Reviewer]
    Dev -->|Same commit| QA[QA Engineer]
    Review --> Gate{Review, QA and CI}
    QA --> Gate
    CI[GitHub Actions] -.->|Checks finish| Gate
    Gate -->|Fix needed| Dev
    Gate -->|Retry limit| Help([You resolve the blocker])
    Gate -->|All pass| Merge([You merge])
    Merge -->|Next task| Lead
    Merge -->|Sprint complete| Release[Release Engineer]
    Release --> Ship([You approve release])

    classDef owner fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    classDef event fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    class Merge,Ship,Help owner
    class Bug,CI event
```

## What wakes the worker?

| GitHub event | What happens on the next poll |
| --- | --- |
| Dev opens a matching PR | The worker checks the task and queues missing review and QA jobs for the same commit. |
| CI finishes overnight | The coordinator checks both reports and CI, then requests a merge or routes a failure to Dev. |
| Someone approves a PR | The worker records the review and checks the PR again. The next task waits for the actual merge and issue closure. |
| A new issue has the `bug` label | The Tech Lead can investigate and leave a local report. An open S1 blocks new development. |

Pending CI waits. A new commit requires new review and QA. The [coordinator](coordinator.md) saves checkpoints locally. Only enabled jobs run, and the worker must be running on an awake machine.

[Back to AgentWhale](../README.md)
