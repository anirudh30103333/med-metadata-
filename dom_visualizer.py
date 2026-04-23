"""
DOM Tree Visualizer
===================
Renders a Medical-Report DOM (xml.etree.ElementTree.Element) as a tree
diagram. Tries Graphviz first (PNG output); falls back to a pure-Python
ASCII box-drawing tree when the `graphviz` package or the system `dot`
binary is not available.

Per the 4th-meeting mentor note: "use a visualizer to draw this DOM
tree. There will be hundreds of such packages available."
"""

import os


def _local_name(tag):
    """Strip XML namespace prefix like {http://...}Tag → Tag."""
    if isinstance(tag, str) and tag.startswith("{"):
        return tag.split("}", 1)[1]
    return tag


def _leaf_label(element):
    """Compose a short label for a leaf element: "Tag: value [unit] (status)"."""
    tag = _local_name(element.tag)
    text = (element.text or "").strip()
    unit = element.get("unit", "") or element.get("standardUnit", "")
    status = element.get("status", "")

    # Condition-branch nodes carry their readable info in attributes
    # (see condition_linker.attach_conditions) — surface those instead of
    # falling back to the near-empty generic label.
    if tag == "Condition":
        name  = element.get("name", "")
        icd10 = element.get("icd10", "")
        return f"Condition: {name}" + (f" ({icd10})" if icd10 else "")
    if tag == "Evidence":
        leaf = (element.get("leaf", "") or "").split("/")[-1]
        op   = element.get("op", "")
        thr  = element.get("threshold", "")
        obs  = element.get("observed", "")
        return f"Evidence: {leaf} {op} {thr} (obs {obs}{' ' + unit if unit else ''})"

    parts = [tag]
    if text:
        parts.append(f": {text}")
    if unit:
        parts.append(f" {unit}")
    if status and status != "unknown":
        parts.append(f" [{status}]")
    return "".join(parts)


def render_ascii(root):
    """Render the DOM as a box-drawing ASCII tree."""
    lines = []

    def walk(el, prefix, is_last, is_root):
        if is_root:
            lines.append(el.tag)
            branch_prefix = ""
        else:
            connector = "`-- " if is_last else "|-- "
            lines.append(prefix + connector + _leaf_label(el))
            branch_prefix = prefix + ("    " if is_last else "|   ")

        children = list(el)
        for i, child in enumerate(children):
            walk(child, branch_prefix, i == len(children) - 1, False)

    walk(root, "", True, True)
    return "\n".join(lines)


def save_ascii(root, filepath):
    text = render_ascii(root)
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    return filepath


def _try_graphviz():
    try:
        import graphviz  # noqa: F401
        return graphviz
    except ImportError:
        return None


def render_graphviz(root, filepath_no_ext):
    """Render the DOM as a PNG via Graphviz. Returns the PNG path, or None
    if Graphviz isn't available."""
    graphviz = _try_graphviz()
    if graphviz is None:
        return None

    dot = graphviz.Digraph(comment="Medical Report DOM")
    dot.attr(rankdir="TB", fontname="Helvetica")
    dot.attr("node", shape="box", style="rounded,filled", fillcolor="#eef5ff",
             fontname="Helvetica", fontsize="10")
    dot.attr("edge", color="#888888")

    counter = {"n": 0}

    def node_id():
        counter["n"] += 1
        return f"n{counter['n']}"

    def walk(el, parent_id=None):
        label = el.tag if len(list(el)) > 0 else _leaf_label(el)
        # Colour leaves by status
        status = el.get("status", "")
        fill = "#eef5ff"
        if status == "abnormal":
            fill = "#ffe5e5"
        elif status == "normal":
            fill = "#e5f8e5"
        elif el.tag == "Extensions":
            fill = "#fff4d6"

        nid = node_id()
        dot.node(nid, label=label, fillcolor=fill)
        if parent_id is not None:
            dot.edge(parent_id, nid)
        for child in el:
            walk(child, nid)

    walk(root)

    try:
        rendered = dot.render(filepath_no_ext, format="png", cleanup=True)
        return rendered
    except Exception:
        # `dot` binary missing on PATH, or any other rendering failure
        return None


def render_svg(root, highlight_tags=("Conditions",)):
    """Render the DOM as an inline SVG tree. Pure Python, no external deps.

    Layout is a simplified tidy-tree pass: assign leaf y-positions
    sequentially, then each internal node's y is the midpoint of its
    children's y. Depth maps linearly to x. Color palette matches the
    Graphviz renderer above so the two look related.
    """
    # Pass 1 — flatten the tree with depth + parent index, and assign
    # sequential y-slots to leaves.
    nodes = []  # list of dicts: {el, depth, children:[idx], y}

    def walk(el, depth, parent_idx):
        idx = len(nodes)
        nodes.append({"el": el, "depth": depth, "parent": parent_idx,
                      "children": [], "y": None})
        if parent_idx is not None:
            nodes[parent_idx]["children"].append(idx)
        for child in list(el):
            walk(child, depth + 1, idx)

    walk(root, 0, None)

    leaf_counter = [0]

    def assign_y(idx):
        node = nodes[idx]
        if not node["children"]:
            node["y"] = leaf_counter[0]
            leaf_counter[0] += 1
            return
        for c in node["children"]:
            assign_y(c)
        child_ys = [nodes[c]["y"] for c in node["children"]]
        node["y"] = (min(child_ys) + max(child_ys)) / 2.0

    assign_y(0)

    # Layout constants
    x_step = 210
    y_step = 34
    pad_x = 20
    pad_y = 20
    box_h = 26

    max_depth = max(n["depth"] for n in nodes)
    width = pad_x * 2 + (max_depth + 1) * x_step + 40
    height = pad_y * 2 + leaf_counter[0] * y_step

    def pos(node):
        cx = pad_x + node["depth"] * x_step
        cy = pad_y + node["y"] * y_step + box_h / 2
        return cx, cy

    def fill_for(el):
        status = el.get("status", "")
        local = _local_name(el.tag)
        if local in highlight_tags or local == "Condition":
            return "#ffe5e5", "#c0392b"
        if local == "Evidence":
            return "#fff6f6", "#e29999"
        if status == "abnormal":
            return "#ffe5e5", "#e74c3c"
        if status == "normal":
            return "#e5f8e5", "#27ae60"
        if local == "Extensions":
            return "#fff4d6", "#d4a017"
        return "#eef5ff", "#6c8ebf"

    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {int(width)} {int(height)}" '
        f'width="{int(width)}" height="{int(height)}" font-family="Segoe UI, Arial, sans-serif" font-size="11">',
        '<style>.node rect{stroke-width:1.5}.edge{stroke:#aaa;fill:none}'
        '.label{dominant-baseline:middle}</style>',
    ]

    # Edges first so boxes render on top
    for n in nodes:
        if n["parent"] is None:
            continue
        px, py = pos(nodes[n["parent"]])
        cx, cy = pos(n)
        px_end = px + 180
        parts.append(
            f'<path class="edge" d="M{px_end:.1f} {py:.1f} '
            f'C{(px_end + cx) / 2:.1f} {py:.1f}, '
            f'{(px_end + cx) / 2:.1f} {cy:.1f}, '
            f'{cx:.1f} {cy:.1f}"/>'
        )

    # Boxes
    for n in nodes:
        el = n["el"]
        cx, cy = pos(n)
        fill, stroke = fill_for(el)
        label = _local_name(el.tag) if list(el) else _leaf_label(el)
        # Truncate overly long labels so layout doesn't explode
        if len(label) > 38:
            label = label[:35] + "…"
        parts.append(
            f'<g class="node">'
            f'<rect x="{cx:.1f}" y="{cy - box_h/2:.1f}" width="180" height="{box_h}" '
            f'rx="5" fill="{fill}" stroke="{stroke}"/>'
            f'<text class="label" x="{cx + 8:.1f}" y="{cy:.1f}" fill="#222">{_xml_escape(label)}</text>'
            f'</g>'
        )

    parts.append('</svg>')
    return "\n".join(parts)


def _xml_escape(s):
    return (str(s).replace("&", "&amp;")
                  .replace("<", "&lt;")
                  .replace(">", "&gt;")
                  .replace('"', "&quot;"))


def visualize(root, output_dir, report_name):
    """Try Graphviz PNG first; fall back to ASCII .txt. Returns the path
    of whatever artifact was produced."""
    os.makedirs(output_dir, exist_ok=True)
    base = os.path.splitext(report_name)[0]
    no_ext = os.path.join(output_dir, base)

    png = render_graphviz(root, no_ext)
    if png and os.path.exists(png):
        return png

    txt_path = no_ext + ".txt"
    save_ascii(root, txt_path)
    return txt_path


if __name__ == "__main__":
    # Smoke test against a tiny DOM
    from dom_generator import map_to_ontology, build_dom
    sample = {
        "patient_info": {"name": "Demo", "age": 40, "gender": "Female"},
        "blood_tests": {
            "Hemoglobin": {"value": 10.5, "unit": "g/dL"},
            "LDL": {"value": 180, "unit": "mg/dL"},
        },
        "radiology": {},
    }
    dom = build_dom(map_to_ontology(sample), "DEMO")
    print(render_ascii(dom))
