"""Hard soap making takes in the cold process (decided 2026-12-18). Idempotent: safe to rerun.

usage: python3 industry_ontology/migration/cold_process_scope.py   (then build_v5.py, export_rdf.py)

The definition of proc:soap_making required boiling and salting out, so the cold-process links R1702, R1703, R1708 and
R1709 (Thorpe 1912, s.v. SOAP: cocoa-nut oil with olive oil, lard or tallow "saponified in the cold") fell outside it,
as the Qwen grading test found. The source treats both as ways of making hard soap: "The following two processes for
the production of hard soaps from oils and fats on a manufacturing scale are chiefly in use: (A) Soap-making by the
cold process, and (B) Soap-making by the hot process" (Thorpe, Dictionary of Applied Chemistry, 2nd ed., vol. 4, 1912,
s.v. SOAP, OCR scan p. 729 [b31355080_0004]). The definition widens to take the cold process in; the links stay where
they are, with their T grades.
"""
from pathlib import Path

CUR = Path(__file__).resolve().parents[1] / "curated"
TABLE = CUR / "curated_v5_definitions.tsv"
PID = "proc:soap_making"
DEFINITION = ("Saponifying fats, oils and rosin with soda lye to make hard soap: chiefly by boiling, the soap being "
              "separated from the spent lye by salting out, and also by the cold process.")
SCOPE_ADD = (" Includes the cold process, in which fats of the cocoa-nut oil group (with some olive oil, lard or "
             "tallow) are stirred with strong caustic soda without boiling or salting out, the glycerine staying in "
             "the soap (marine soaps).")
BASIS_ADD = ("; cold process added 2026-12-18 from Thorpe 1912 vol. 4 s.v. SOAP (scan p. 729): 'two processes for the "
             "production of hard soaps ... (A) Soap-making by the cold process, and (B) Soap-making by the hot process'")


def main():
    # edit the one line in place: the table is written unquoted, and a csv writer would re-quote other rows
    lines = TABLE.read_text(encoding="utf-8").split("\n")
    cols = lines[0].split("\t")
    (i,) = [i for i, l in enumerate(lines) if l.startswith(PID + "\t")]
    r = dict(zip(cols, lines[i].split("\t")))
    r["definition"] = DEFINITION
    if "cold process" not in r["scope_note"]:
        r["scope_note"] = r["scope_note"].rstrip() + SCOPE_ADD
    if "cold process added" not in r["definition_basis"]:
        r["definition_basis"] = r["definition_basis"].rstrip() + BASIS_ADD
    lines[i] = "\t".join(r[c] for c in cols)
    TABLE.write_text("\n".join(lines), encoding="utf-8")
    print(f"{PID}: definition takes in the cold process")

if __name__ == "__main__":
    main()
