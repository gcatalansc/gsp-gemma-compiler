# GSP Semantic Graph Index

- Status: pass
- Graph version: gspgemma-semantic-graph-v1
- Nodes: 365
- Edges: 1029

## Node Types

| type | count |
| --- | ---: |
| claim | 84 |
| document | 18 |
| entity | 155 |
| evidence | 108 |

## Edge Types

| type | count |
| --- | ---: |
| contradicts | 1 |
| depends_on | 836 |
| supports | 192 |

## Inspection

Every graph node and edge includes provenance support and support_hash.
The graph is rich offline; runtime sends only compact path cards to the model.
