# Superseded: Layer-1 grounding and SKOS scripts before v4

Earlier generations of the Layer-1 commodity grounding and SKOS export, moved here from `human_trade/scripts/` on
2026-12-09 so that folder holds only scripts the build runs. None is called by `scripts/build_all.sh` or imported
by another script; they are kept for the record, since the review notes in `human_trade/layer1_human/grounding/`
(`OPUS_SKOS_REVIEW.md`, `OPUS_SKOS_REVIEW_V3.md`) discuss their output.

| Script | Replaced by |
| --- | --- |
| `ground_commodities_v2.py`, `ground_commodities_v3.py` | `human_trade/scripts/build_skos_v4.py` |
| `build_layer1_concepts_v3.py` | `human_trade/scripts/build_skos_v4.py` |
| `export_layer1_skos_v3.py`, `export_layer1_skos_and_report.py` | `human_trade/scripts/build_skos_v4.py` |

`ground_places_v2.py` is not superseded: it is still the place and polity grounding step of the build.
