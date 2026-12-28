# How it works

```mermaid
flowchart TD
    PM[Product Manager] -->|You approve the scope| Arch[Architect]
    Arch -->|You approve the design| Lead[Tech Lead]
    Lead -->|Assign task| Dev[Developer]
    Dev --> Review[Code Reviewer]
    Dev --> QA[QA Engineer]
    Review --> Check{Review, QA and CI}
    QA --> Check
    Check -->|Fix needed| Dev
    Check -->|All pass| Merge([You merge])
    Merge -->|Sprint complete| Release[Release Engineer]
    Release --> Ship([You approve release])

    classDef owner fill:#ccfbf1,stroke:#0f766e,color:#134e4a
    class Merge,Ship owner
```

The [coordinator](coordinator.md) saves progress between sessions. Each code change needs fresh review and QA.

[Back to AgentWhale](../README.md)
