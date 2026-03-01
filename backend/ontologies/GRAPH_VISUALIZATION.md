# Knowledge Graph Visualization

Generate interactive HTML files to inspect the Knowledge Graph built from ontology data.

## Setup

```bash
cd backend && source venv/bin/activate
```

## Commands

```bash
# Type-level meta-graph (7 node types, ~12 edges)
python scripts/visualize_graph.py --mode type --output type_graph.html

# Subgraph around a specific node
python scripts/visualize_graph.py --center "profession:software_developers" --depth 2 --output sw_dev.html

# Default subgraph (center: education:information_technology, depth: 2)
python scripts/visualize_graph.py
```

Then open the output file:

```bash
open type_graph.html
```

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--mode` | `subgraph` | `type` for type-level meta-graph, `subgraph` for BFS neighborhood |
| `--center` | `education:information_technology` | Starting node ID for subgraph mode |
| `--depth` | `2` | BFS hops from center |
| `--limit` | `20` | Max neighbors per hop |
| `--min-weight` | `0.2` | Minimum edge weight to include |
| `--output` | `graph_viz.html` | Output HTML file path |

## Node ID Format

Node IDs follow the pattern `type:key`, e.g.:
- `profession:software_developers`
- `industry:artificial_intelligence`
- `education:information_technology`
- `skill:python`
