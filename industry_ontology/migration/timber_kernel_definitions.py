"""Definitions for the four woods and palm kernels added on main after definitions_v1 (2026-12-25). Idempotent.

usage: python3 industry_ontology/migration/timber_kernel_definitions.py   (then build_v5.py, release_tests.py)

The woods came from the Stage 2 timber test (2026-12-21), palm kernels from the soap test; main had no definitions
table for them. Written from the entries their links cite, with the Britannica 1911 (vol. 7 s.v. DEAL, vol. 10 s.v.
FIR, vol. 21 s.v. PINE, vol. 26 s.v. TIMBER) for the trade names. Every alternative label was found in the OCR
volumes the links cite or in the Britannica 1842 and 1853-60. Also points the neighbouring definitions at the new
ids, and drops "definition not yet written" from the material notes.
"""
from pathlib import Path

CUR = Path(__file__).resolve().parents[1] / "curated"
BASIS = "proposed (2026-12-25); "

NEW = [
    ("mat:northern_pine",
     "The wood of the Scotch fir (Pinus sylvestris) from the Baltic, Russia, Scandinavia and Scotland, sold as red or "
     "yellow deal and used for building and joinery.",
     "Includes Baltic, Memel, Riga, Dantzic and Scotch fir where the wood is meant, hewn or sawn into planks, deals and "
     "battens. Use it where the source names the kind of wood; the customs heading Fir covers every pine, fir and spruce.",
     "Not white deal (mat:white_deal), nor American pines (mat:american_white_pine). Not 'yellow pine', an American wood. "
     "Some red-hearted Norway spruce was also sold in England as red deal. Not timber with no kind named "
     "(mat:timber_hewn, mat:timber_sawn). Not masts (mat:masts) or tar (mat:tar).",
     "red deal; yellow deal; Scotch fir; Baltic fir; Memel fir; Riga fir; Dantzic fir",
     "R2402 Waterston 1847 s.v. PINE p. 532; R2406 Spons ii 1882 p. 2019; Britannica 1911 s.v. DEAL, FIR, PINE"),
    ("mat:white_deal",
     "The wood of the Norway spruce (Abies or Picea excelsa) from Norway, Sweden and the Baltic, imported in spars and "
     "deals for cheap joinery, furniture linings and packing-cases.",
     "Includes white or Christiania deal, white fir and Norway spruce where the wood is meant, as spars, poles or deals.",
     "Not red or yellow deal (mat:northern_pine), nor the spruces of North America (mat:american_spruce). Not American "
     "white pine (mat:american_white_pine), despite the name. Not sawn timber with no kind named (mat:timber_sawn). "
     "Not wood pulp (mat:wood_pulp).",
     "Christiania deal; Norway spruce; Norway spruce fir; white fir",
     "R2403 Waterston 1847 s.v. PINE p. 532; R2407 Spons ii 1882 p. 2014; Britannica 1911 s.v. DEAL, FIR"),
    ("mat:american_white_pine",
     "The soft, clean wood of Pinus strobus from Canada and the northern United States, imported in large logs and deals "
     "for joinery and ships' decks and fittings.",
     "Includes white pine, Weymouth pine and the Quebec yellow pine of the British trade. Read 'yellow pine' as this wood "
     "only where Quebec or Canada is named or clear from the passage.",
     "Not 'New York yellow pine' (Pinus mitis) or American pitch pine, which have no id. Not white deal (mat:white_deal), "
     "Baltic yellow deal (mat:northern_pine) or American spruce (mat:american_spruce). Not timber with no kind named "
     "(mat:timber_hewn, mat:timber_sawn). Not masts (mat:masts), though New England masts were of this wood.",
     "white pine; Weymouth pine; Quebec yellow pine",
     "R2415 McCulloch 1850 s.v. PINE p. 1023; R2416 consular return, Falmouth 1855; Britannica 1911 s.v. PINE, TIMBER. "
     "Spons ii 1882 p. 2020 differs, giving Quebec yellow pine as Pinus variabilis"),
    ("mat:american_spruce",
     "The wood of the white, black and red spruces of British North America and the northern United States, imported in "
     "planks and deals and for ships' yards.",
     "Includes American white, black and red spruce where the wood is meant, as deals, planks or spars.",
     "Not Norway spruce (mat:white_deal). Not American white pine (mat:american_white_pine). Not hemlock spruce, whose "
     "bark was a tanning material. Not essence of spruce or spruce beer, which are drinks. Not sawn timber with no kind "
     "named (mat:timber_sawn).",
     "white spruce; black spruce; red spruce",
     "R2409 Spons ii 1882 p. 2021; Waterston 1847 s.v. PINE p. 532 (black or red spruce, for the yards of ships)"),
    ("mat:palm_kernels",
     "The kernel of the oil-palm nut (Elaeis guineensis), shelled in West Africa and shipped to Europe to be crushed for "
     "palm-kernel oil and cattle cake.",
     "Includes the kernels called palm-nuts in the trade. Customs entered them with ground nuts, copra and others as nuts "
     "and kernels for expressing oil.",
     "Not palm-kernel or palm-nut oil (mat:palm_kernel_oil). Not palm oil (mat:palm_oil), which comes from the pulp of "
     "the same fruit. Not the nuts of other palms, such as coconuts or vegetable ivory.",
     "palm-nuts",
     "R2411 Spons ii 1882 s.v. OILS p. 1408; R2413 Lewkowitsch 1904 ii p. 741"),
]

# (concept, old words in its exclusion note, new words)
POINTERS = [
    ("mat:palm_kernel_oil", "Not the kernels as seed.", "Not the kernels (mat:palm_kernels)."),
    ("mat:timber_hewn", "Not cabinet or dye woods",
     "Not a pine or spruce named by kind (mat:northern_pine, mat:white_deal, mat:american_white_pine, "
     "mat:american_spruce). Not cabinet or dye woods"),
    ("mat:timber_sawn", "Not joinery (mat:joinery)",
     "Not a pine or spruce named by kind (mat:northern_pine, mat:white_deal, mat:american_white_pine, "
     "mat:american_spruce). Not joinery (mat:joinery)"),
]


def main():
    p = CUR / "curated_v5_definitions.tsv"
    lines = p.read_text(encoding="utf-8").rstrip("\n").split("\n")
    cols = lines[0].split("\t")
    x = cols.index("exclusion_note")
    row = {l.split("\t")[0]: i for i, l in enumerate(lines)}
    added = 0
    for cid, d, s, e, alt, basis in NEW:
        if cid not in row:
            r = dict(concept_id=cid, definition=d, scope_note=s, exclusion_note=e, alt_labels=alt, hidden_labels="",
                     definition_basis=BASIS + basis)
            lines.append("\t".join(r[c] for c in cols))
            added += 1
    for cid, old, new in POINTERS:
        f = lines[row[cid]].split("\t")
        if new not in f[x]:
            assert old in f[x], (cid, old)
            f[x] = f[x].replace(old, new)
            lines[row[cid]] = "\t".join(f)
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")

    m = CUR / "curated_v5_materials.tsv"
    t = m.read_bytes().decode("utf-8")
    for a in ("; definition not yet written.", " Definition not yet written."):
        t = t.replace(a, "." if a.startswith(";") else "")
    m.write_bytes(t.encode("utf-8"))
    print(f"{added} definitions added ({len(lines) - 1} in all)")


if __name__ == "__main__":
    main()
