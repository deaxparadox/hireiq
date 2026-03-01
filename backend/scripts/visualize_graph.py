#!/usr/bin/env python3
"""Generate a standalone interactive HTML visualization of the Knowledge Graph.

Uses vis-network.js from CDN — zero npm/pip dependencies beyond the existing
project virtualenv.

Usage:
    cd backend && source venv/bin/activate

    # Type-level meta-graph (7 nodes, ~12 edges)
    python scripts/visualize_graph.py --mode type --output type_graph.html

    # Subgraph around a profession
    python scripts/visualize_graph.py --center "profession:software_developers" --depth 2 --output sw_dev.html

    # Subgraph around education (default center)
    python scripts/visualize_graph.py
"""

import argparse
import json
import os
import sys
import html as html_mod

# Add backend/ to sys.path so `core.*` imports resolve when run from any CWD
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from core.ontology_cache import init_ontology_cache, get_ontology_cache
from core.knowledge_graph import (
    build_knowledge_graph,
    export_subgraph,
    export_type_connectivity,
)

# Node type -> hex color
NODE_COLORS = {
    "industry": "#FF6B6B",
    "profession": "#4ECDC4",
    "education": "#45B7D1",
    "skill": "#96CEB4",
    "location": "#FFEAA7",
    "language": "#DDA0DD",
    "career_level": "#FFB347",
}

# Fallback for unknown types
DEFAULT_COLOR = "#CCCCCC"


def _build_graph_data(args):
    """Build the graph and return (data_dict, mode_label) tuple."""
    print("Loading ontology cache...")
    init_ontology_cache()
    cache = get_ontology_cache()

    print("Building knowledge graph...")
    graph = build_knowledge_graph(cache)
    stats = graph.stats()
    print(
        f"Graph built: {stats['node_count']} nodes, "
        f"{stats['edge_count']} edges "
        f"({stats['build_time_ms']:.0f}ms)"
    )

    if args.mode == "type":
        print("Exporting type connectivity graph...")
        data = export_type_connectivity(graph=graph)
        return data, "type"
    else:
        print(f"Exporting subgraph: center={args.center}, depth={args.depth}")
        data = export_subgraph(
            center_id=args.center,
            depth=args.depth,
            limit=args.limit,
            min_weight=args.min_weight,
            graph=graph,
        )
        if not data["nodes"]:
            print(f"ERROR: No nodes found for center_id='{args.center}'")
            print("Check that the node ID exists in the graph.")
            sys.exit(1)
        return data, "subgraph"


def _type_graph_to_vis(data):
    """Convert export_type_connectivity output to vis-network nodes/edges."""
    vis_nodes = []
    for nt in data["node_types"]:
        vis_nodes.append({
            "id": nt,
            "label": nt.replace("_", " ").title(),
            "color": NODE_COLORS.get(nt, DEFAULT_COLOR),
            "shape": "dot",
            "size": 30,
            "font": {"size": 16, "color": "#333"},
            "title": f"Type: {nt}",
        })

    vis_edges = []
    for edge in data["edges"]:
        label = ", ".join(edge["edge_types"])
        vis_edges.append({
            "from": edge["src_type"],
            "to": edge["dst_type"],
            "label": str(edge["count"]),
            "title": f"{edge['src_type']} → {edge['dst_type']}\n"
                     f"Types: {label}\nCount: {edge['count']}",
            "width": max(1, min(8, edge["count"] / 50)),
            "arrows": "to",
            "color": {"color": "#888", "highlight": "#333"},
            "font": {"size": 11, "color": "#666", "align": "top"},
        })

    return vis_nodes, vis_edges


def _subgraph_to_vis(data, center_id):
    """Convert export_subgraph output to vis-network nodes/edges."""
    vis_nodes = []
    for node in data["nodes"]:
        is_center = node["id"] == center_id
        nt = node["type"]
        vis_nodes.append({
            "id": node["id"],
            "label": node["name"],
            "color": NODE_COLORS.get(nt, DEFAULT_COLOR),
            "shape": "dot",
            "size": 25 if not is_center else 40,
            "font": {"size": 12 if not is_center else 16, "color": "#333"},
            "title": f"ID: {node['id']}\nType: {nt}\nName: {node['name']}",
            "borderWidth": 4 if is_center else 1,
            "borderWidthSelected": 4,
        })

    vis_edges = []
    for edge in data["edges"]:
        w = edge["weight"]
        vis_edges.append({
            "from": edge["src"],
            "to": edge["dst"],
            "label": edge["type"].replace("_", " "),
            "title": f"{edge['src']} → {edge['dst']}\n"
                     f"Type: {edge['type']}\nWeight: {w}",
            "width": max(1, w * 5),
            "arrows": "to",
            "color": {"color": "#aaa", "highlight": "#333"},
            "font": {"size": 9, "color": "#888", "align": "top"},
        })

    return vis_nodes, vis_edges


def _generate_html(vis_nodes, vis_edges, mode, center_id):
    """Generate a self-contained HTML string with vis-network."""
    node_count = len(vis_nodes)
    edge_count = len(vis_edges)

    # Determine title/subtitle
    if mode == "type":
        title = "Knowledge Graph — Type Connectivity"
        subtitle = f"{node_count} node types, {edge_count} type-level edges"
    else:
        title = "Knowledge Graph — Subgraph"
        subtitle = f"Center: {html_mod.escape(center_id)} | {node_count} nodes, {edge_count} edges"

    # Build legend HTML from NODE_COLORS
    legend_items = ""
    for nt, color in NODE_COLORS.items():
        legend_items += (
            f'<div style="display:flex;align-items:center;gap:6px;margin:3px 0">'
            f'<span style="display:inline-block;width:14px;height:14px;'
            f'border-radius:50%;background:{color}"></span>'
            f'<span style="font-size:13px">{nt.replace("_", " ").title()}</span>'
            f'</div>'
        )

    nodes_json = json.dumps(vis_nodes)
    edges_json = json.dumps(vis_edges)

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{html_mod.escape(title)}</title>
<script src="https://unpkg.com/vis-network/standalone/umd/vis-network.min.js"></script>
<style>
  * {{ margin: 0; padding: 0; box-sizing: border-box; }}
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
         background: #f5f5f5; }}
  #header {{
    background: #2c3e50; color: #fff; padding: 14px 24px;
    display: flex; justify-content: space-between; align-items: center;
  }}
  #header h1 {{ font-size: 18px; font-weight: 600; }}
  #header .stats {{ font-size: 13px; color: #bdc3c7; }}
  #legend {{
    position: absolute; top: 70px; right: 16px;
    background: rgba(255,255,255,0.95); border: 1px solid #ddd;
    border-radius: 8px; padding: 12px 16px; z-index: 10;
    box-shadow: 0 2px 8px rgba(0,0,0,0.1);
  }}
  #legend h3 {{ font-size: 13px; margin-bottom: 6px; color: #555; }}
  #graph {{ width: 100%; height: calc(100vh - 52px); }}
</style>
</head>
<body>
<div id="header">
  <h1>{html_mod.escape(title)}</h1>
  <span class="stats">{html_mod.escape(subtitle)}</span>
</div>
<div id="legend">
  <h3>Node Types</h3>
  {legend_items}
</div>
<div id="graph"></div>
<script>
  var nodes = new vis.DataSet({nodes_json});
  var edges = new vis.DataSet({edges_json});
  var container = document.getElementById('graph');
  var data = {{ nodes: nodes, edges: edges }};
  var options = {{
    physics: {{
      solver: 'barnesHut',
      barnesHut: {{
        gravitationalConstant: -3000,
        centralGravity: 0.3,
        springLength: 150,
        springConstant: 0.04,
        damping: 0.09,
      }},
      stabilization: {{ iterations: 200 }},
    }},
    interaction: {{
      hover: true,
      tooltipDelay: 100,
      zoomView: true,
      dragView: true,
    }},
    edges: {{
      smooth: {{ type: 'continuous' }},
    }},
    nodes: {{
      shadow: true,
    }},
  }};
  var network = new vis.Network(container, data, options);
</script>
</body>
</html>"""


def main():
    parser = argparse.ArgumentParser(
        description="Generate interactive HTML visualization of the Knowledge Graph."
    )
    parser.add_argument(
        "--center",
        default="education:information_technology",
        help="Center node ID for subgraph mode (default: education:information_technology)",
    )
    parser.add_argument(
        "--depth", type=int, default=2,
        help="BFS depth (default: 2)",
    )
    parser.add_argument(
        "--limit", type=int, default=20,
        help="Max neighbors per hop (default: 20)",
    )
    parser.add_argument(
        "--min-weight", type=float, default=0.2,
        help="Minimum edge weight to include (default: 0.2)",
    )
    parser.add_argument(
        "--mode", choices=["type", "subgraph"], default="subgraph",
        help="Visualization mode: 'type' for type-level meta-graph, "
             "'subgraph' for BFS neighborhood (default: subgraph)",
    )
    parser.add_argument(
        "--output", default="graph_viz.html",
        help="Output HTML file path (default: graph_viz.html)",
    )

    args = parser.parse_args()

    data, mode = _build_graph_data(args)

    if mode == "type":
        vis_nodes, vis_edges = _type_graph_to_vis(data)
    else:
        vis_nodes, vis_edges = _subgraph_to_vis(data, args.center)

    html_content = _generate_html(vis_nodes, vis_edges, mode, args.center)

    with open(args.output, "w", encoding="utf-8") as f:
        f.write(html_content)

    print(f"Wrote {args.output} ({len(vis_nodes)} nodes, {len(vis_edges)} edges)")
    print(f"Open in browser: open {args.output}")


if __name__ == "__main__":
    main()
