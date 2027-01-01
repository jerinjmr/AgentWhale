# How AgentWhale works

This example enables collaboration and dynamic allocation. You approve the plan. The seven agents share context through GitHub. Run each step yourself or let the [optional worker](automation.md) check for changes between sessions.

```mermaid
flowchart TD
    PM[Product Manager] <-->|Requirements and feasibility| Arch[Architect]
    Arch -->|You approve scope and design| Lead[Tech Lead]
    PM -.->|Sprint priorities| Lead
    Bug[New bug] -.-> Lead
    Lead --> Cases[QA designs cases with PM and Architect]
    Cases -->|Approved tasks| Dev[Developers 1 to 5]
    Dev -->|Each PR| Review[Code Reviewer]
    Dev -->|Same commit| QA[QA Engineer]
    Review --> Gate{Review, QA and CI}
    QA --> Gate
    CI[GitHub Actions] -.-> Gate
    Gate -->|Failure| Route{Tech Lead routes findings}
    Route -->|Code fix| Dev
    Route -->|Test| QA
    Route -->|Requirement| PM
    Route -->|Design| Arch
    Route -->|Infrastructure| Operator[Runner operator checks retry allowance]
    Operator -->|Reconciled rerun| CI
    Route -->|Third matching head| Lead
    Route -->|Unknown cause or exhausted limit| Help([Specialist and owner review])
    Gate -->|All pass| Sign[Independent Architect and Tech Lead reviews]
    Sign -->|Changes needed| Route
    Sign -->|Both pass| Risk{Eligible for automatic merge?}
    Risk -->|No| Human([Owner merges])
    Risk -->|Yes| Auto[Runner merges pinned commit]
    Auto --> Merge[Verify closure and regression checks]
    Human --> Merge
    Merge -->|More tasks| Lead
    Merge -->|Sprint complete| Check[QA evidence and PM acceptance]
    Check --> Retro[Review sprint evidence and propose practices]
    Retro --> Decide([Owner reviews report and lessons])
    Decide -->|Rework| Lead
    Decide -->|Close or accept risks| Lessons[Save project lessons locally]
    Lessons -.->|Apply in future work| Cases
    Lessons --> Release[Release Engineer]
    Release --> Ship([You approve release])

    classDef owner fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    classDef event fill:#e0f2fe,stroke:#0369a1,color:#0c4a6e
    class Human,Decide,Ship,Help owner
    class Bug,CI event
```

## What wakes the worker?

| GitHub event | What happens on the next poll |
| --- | --- |
| Dev opens a matching PR | The worker checks the task and queues missing review and QA jobs for the same commit. |
| CI finishes overnight | The coordinator checks both reports and CI, then requests a merge or routes a failure for investigation. |
| Someone approves a PR | The worker records the review and checks the PR again. Independent tasks can run ahead. The merge checkpoint waits for issue closure. |
| A new issue has the `bug` label | The Tech Lead can investigate and leave a local report. An open S1 blocks new development. |

Pending CI waits. A new commit requires new review and QA. The [coordinator](coordinator.md) saves checkpoints locally. Only enabled jobs run, and the worker must be running on an awake machine.

[Back to AgentWhale](../README.md)
