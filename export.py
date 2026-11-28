"""Экспорт списка покупок в txt."""


def export_shopping_txt(path, items):
    """Записывает список покупок: [ ] — надо купить, [x] — куплено."""
    lines = []
    for it in items:
        mark = "[x]" if it["bought"] else "[ ]"
        text = f"{it['name']} — {it['amount']}" if it["amount"] else it["name"]
        lines.append(f"{mark} {text}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
