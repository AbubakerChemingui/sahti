# UML diagrams

Every diagram has its **source text** in [`src/`](src/) (Mermaid, `.mmd`) and a **PNG** rendered from it in this folder. The PNGs are generated, never edited by hand: after changing a source, run `scripts/render_diagrams.sh` (needs Node.js) and commit both files.

| UML diagram (course requirement) | Image | Source | Described in |
|---|---|---|---|
| **Use-case diagram** — 4 actors, UC-01 – UC-07 with «include» / «extend» | [d0_use_cases.png](d0_use_cases.png) | [src/d0_use_cases.mmd](src/d0_use_cases.mmd) | [RE §10](../reference/RE.md) |
| **Component diagram** — modules of the backend and the client | [d1_components.png](d1_components.png) | [src/d1_components.mmd](src/d1_components.mmd) | [SDD §2.2](../reference/SDD.md), [architecture §2](../architecture.md) |
| **Deployment view** — course demo (as built) and v1 pilot target | [d10_deployment.png](d10_deployment.png) | [src/d10_deployment.mmd](src/d10_deployment.mmd) | [SDD §2.4](../reference/SDD.md), [architecture §2](../architecture.md) |
| **Class diagram** — domain model | [d2_domain.png](d2_domain.png) | [src/d2_domain.mmd](src/d2_domain.mmd) | [SDD §3.1](../reference/SDD.md) |
| **Class diagram** — services and interfaces | [d3_services.png](d3_services.png) | [src/d3_services.mmd](src/d3_services.mmd) | [SDD §3.1](../reference/SDD.md) |
| **Class diagram** — clinical data | [d4_clinical.png](d4_clinical.png) | [src/d4_clinical.mmd](src/d4_clinical.mmd) | [SDD §3.1](../reference/SDD.md) |
| **Sequence diagram SD-01** — consultation with button answers (critical flow 1) | [d5_seq_consult.png](d5_seq_consult.png) | [src/d5_seq_consult.mmd](src/d5_seq_consult.mmd) | [SDD §6.1](../reference/SDD.md) |
| **Sequence diagram SD-02** — own words with a danger notice (critical flow 2) | [d6_seq_ownwords.png](d6_seq_ownwords.png) | [src/d6_seq_ownwords.mmd](src/d6_seq_ownwords.mmd) | [SDD §6.2](../reference/SDD.md) |
| **Sequence diagram SD-03** — import and activate clinical data (critical flow 3) | [d7_seq_data.png](d7_seq_data.png) | [src/d7_seq_data.mmd](src/d7_seq_data.mmd) | [SDD §6.3](../reference/SDD.md) |
| ER diagram — database schema | [d8_er.png](d8_er.png) | [src/d8_er.mmd](src/d8_er.mmd) | [SDD §4.1](../reference/SDD.md) |
| Screen flow | [d9_screens.png](d9_screens.png) | [src/d9_screens.mmd](src/d9_screens.mmd) | [SDD §5.1](../reference/SDD.md) |

The same Mermaid text is also embedded in the SDD and in `architecture.md`, so GitHub draws it inline. When you change a diagram, change the `.mmd` file and the embedded copy in the same PR.

Mermaid has no native use-case notation: in `d0_use_cases`, actors are round nodes, use cases are ovals inside the system boundary, and «include» / «extend» are labelled dashed arrows.
