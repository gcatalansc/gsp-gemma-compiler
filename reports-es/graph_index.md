# GSP Semantic Graph Index

- Status: pass
- Graph version: gspgemma-semantic-graph-v1
- Nodes: 379
- Edges: 887

## Node Types

| type | count |
| --- | ---: |
| claim | 90 |
| document | 18 |
| entity | 163 |
| evidence | 108 |

## Edge Types

| type | count |
| --- | ---: |
| contradicts | 1 |
| depends_on | 688 |
| supports | 198 |

## Inspection

Every graph node and edge includes provenance support and support_hash.
The graph is rich offline; runtime sends only compact path cards to the model.
