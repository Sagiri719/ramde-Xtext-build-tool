# Requirements Metamodel

## Metamodel

```mermaid
classDiagram
    class ReqModel {
        name: String
    }
    class Requirement {
        name: String
        title: String
        description: String
        status: RequirementStatus
        priority: RequirementPriority
        verificationMethod: VerificationMethod
        type: RequirementType
        author: String
        risk: RequirementRisk
    }
    class Risk {
        name: String
        description: String
    }
    ReqModel "1" o-- "0..*" Requirement : has
    ReqModel "1" o-- "0..*" Risk : risks
    Requirement "0..*" --> "0..*" Requirement : requirement
    Requirement "0..*" --> "0..*" Risk : mitigates
```

## Enumerations

| Attribute | Values |
|-----------|--------|
| `status` | `DRAFT`, `REVIEW`, `APPROVED`, `REJECTED` |
| `priority` | `LOW`, `MEDIUM`, `HIGH`, `CRITICAL` |
| `verificationMethod` | `ANALYSIS`, `DEMONSTRATION`, `INSPECTION`, `TEST` |
| `type` | `FUNCTIONALITY`, `USABILITY`, `RELIABILITY`, `SUPORTABILITY` |
| `risk` | `LOW`, `MEDIUM`, `HIGH` |

When omitted, requirement attributes default to `DRAFT` status, `LOW` priority, `ANALYSIS` verification method, `FUNCTIONALITY` type, and `LOW` risk.

## Constraints and Derived Values

- Requirement names are unique within a `ReqModel`; risk names are independently unique within that model.
- A requirement cannot list itself as a sub-requirement.
- An `APPROVED` requirement must have an author and cannot refine a `REJECTED` requirement.
- Every risk must have a non-empty description.
- `ReqModel.requirementCount` is the number of requirements directly contained in `has`.