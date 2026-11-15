from typing import Dict, Optional, Any


def render_intermediate_matrix(
    axes: Dict[str, Optional[float]],
    current_target: Optional[str],
    is_current: bool,
    lp: Dict[str, str],
) -> str:
    """Формирует HTML-разметку матрицы экстремумов 2x3 с цветовой индикацией этапов."""
    col_width = 12
    header = "            " + f"{'X':^{col_width}}{'Y':^{col_width}}{'Z':^{col_width}}\n"

    structure = [
        {"label": "  MAX:      ", "X": "Xmax", "Y": "Ymax", "Z": "Zmax"},
        {"label": "  MIN:      ", "X": "Xmin", "Y": "Ymin", "Z": "Zmin"},
    ]

    has_missing = False
    has_loaded = False
    rows_html = []

    for row in structure:
        line = [row["label"]]
        for axis in ("X", "Y", "Z"):
            var_name = row[axis]
            val = axes.get(var_name)
            if val is None:
                has_missing = True
                line.append(
                    f"<span style='color: #D32F2F; font-weight: bold;'>{var_name:^{col_width}}</span>"
                )
            elif is_current and current_target == var_name:
                line.append(
                    f"<span style='color: #1A237E; font-weight: bold;'>{val:^{col_width}.4f}</span>"
                )
            else:
                has_loaded = True
                line.append(f"<span style='color: black;'>{val:^{col_width}.4f}</span>")
        rows_html.append("".join(line))

    body = "\n".join(rows_html) + "\n  " + "-" * 45 + "\n"

    legend_parts = []
    if has_missing:
        legend_parts.append(
            f"<span style='color: #D32F2F; font-weight: bold;'>{lp['matrix_missing']}</span>"
        )
    if has_loaded:
        legend_parts.append(
            f"<span style='color: black;'>{lp['matrix_loaded']}</span>"
        )
    if is_current:
        legend_parts.append(
            f"<span style='color: #1A237E; font-weight: bold;'>{lp['matrix_current']}</span>"
        )

    return (
        "<pre style='font-family: \"Courier New\"; font-size: 10pt; line-height: 1.2;'>"
        f"{header}{body}{''.join(legend_parts)}"
        "</pre>"
    )


def render_intermediate_log(meta_dict: Dict[str, Any], lp: Dict[str, str]) -> str:
    """Формирует текстовый отчет по зафиксированным осям для нижнего поля IntermediateDialog."""
    lines = []
    for var_name in ("Xmin", "Xmax", "Ymin", "Ymax", "Zmin", "Zmax"):
        if var_name in meta_dict:
            meta = meta_dict[var_name]
            val = meta.get("extreme_value", 0.0)
            ts = meta.get("timestamp", "")
            lines.append(
                f"{var_name}:\n"
                f"{lp['report_val']} {val:.4f}\n"
                f"{lp['report_time']} {ts}\n"
                + "-" * 40
            )
    return "\n".join(lines)
