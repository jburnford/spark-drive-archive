"""Write prompt_v5_links.md: prompt_head.md plus the current material list (rerun when materials change)."""
import csv
from pathlib import Path
HERE = Path(__file__).resolve().parent
rows = list(csv.DictReader(open(HERE.parent.parent / "curated/curated_v5_materials.tsv", encoding="utf-8"), delimiter="\t"))
mats = "\n".join(f"{r['material_id']}: {r['material_label']}" for r in sorted(rows, key=lambda r: r["material_id"]))
(HERE / "prompt_v5_links.md").write_text((HERE / "prompt_head.md").read_text(encoding="utf-8") + "\n" + mats + "\n", encoding="utf-8")
print(len(rows), "materials")
