# London Gazette partnership notices, 1789–1914: the rule parser

21 December 2026. Step 1 of `PLAN.md`, after the 1843–46 pilot (`PILOT_1843_1846.md`). Nothing here is committed.

## How to run it

1. **On spark** (about 2½ minutes on 16 workers):

   ```
   python3 -I firms_gazette_notices.py --ocr11 /mnt/data/jic823/ocr_releases/ocr_11 --step0 step0 \
       --from 1789-01-01 --to 1915-01-01 --partnerships --workers 16 --out lg_partnerships_1789_1914.jsonl.gz
   ```

   - It segments the 14,561 Gazette issues dated 1789–1914 with The_London_Gazette's step-0 segmenter.
   - It keeps every notice that names a partnership in its opening: 396,870 notices, 62 MB.
   - It runs in `/mnt/data/jic823/firms_pilot/`.
2. **Locally** (about 45 seconds): `python3 scripts/firms_gazette_partnerships.py`
   - It keeps the partnership notices themselves: the classifier's partnership type, plus other notices that say a
     partnership was dissolved, determined or expired. Bankruptcy, estate and Chancery notices are left out.
   - It reads their fields by rule.
   - The result is **267,260 records** in `build/firms/lg_partnership_records.tsv.gz` (36 MB).

## Fields

| Field | What it holds |
|---|---|
| `partners` | The partners named after "between (us) (the undersigned)". When the opening names none, they come from the signatures. A partner named further on ("…, of Jersey, and Maurice Jewell, of …") is added from the signatures. |
| `firm` | The firm's name or style, after "under / in / by the (style or) firm (or name) of". |
| `trade` | After "as", "in the trade or business of" or "carrying on business as". In older notices, the description after the place ("of Farnham, in the County of Surrey, Victuallers"). |
| `address` | Up to the city, county, borough or town, or "London". |
| `london` | `yes`: city or county of London, Westminster, Southwark, Middlesex, or a metropolitan parish in Surrey or Kent. `outer`: a Middlesex town outside the metropolis. `no`: elsewhere. `unknown`: no place read. |
| `retiring` | "So far as / as far as regards …", "as to the said …". |
| `continuing` | "By whom the business will be carried on …". |
| `dissolved_on`, `dated` | The date of the dissolution, and the date the notice was signed. |
| `notice_id`, `issue`, `date`, `source_url` | Where to cite and see the notice. |
| `text` | The first 1,500 characters of the notice. |

Every field is as printed (OCR included: "Bookfellers", "Printfellers"). A record is a finding aid.

## Coverage

| Decade | Notices | Partners | Firm | Trade | Address | London yes |
|---|---|---|---|---|---|---|
| 1789 | 354 | 96% | 39% | 56% | 59% | 125 |
| 1790s | 5,357 | 96% | 47% | 56% | 64% | 1,541 |
| 1800s | 10,613 | 96% | 52% | 64% | 71% | 2,684 |
| 1810s | 16,831 | 96% | 52% | 72% | 74% | 4,436 |
| 1820s | 17,615 | 97% | 51% | 79% | 75% | 4,385 |
| 1830s | 20,131 | 97% | 55% | 84% | 79% | 4,746 |
| 1840s | 23,553 | 98% | 61% | 88% | 81% | 5,450 |
| 1850s | 25,148 | 98% | 68% | 90% | 83% | 5,801 |
| 1860s | 28,282 | 98% | 76% | 92% | 85% | 6,991 |
| 1870s | 30,880 | 99% | 84% | 95% | 88% | 8,027 |
| 1880s | 28,346 | 99% | 90% | 96% | 90% | 8,292 |
| 1890s | 25,829 | 99% | 95% | 97% | 85% | 7,061 |
| 1900s | 24,232 | 99% | 97% | 97% | 88% | 6,569 |
| 1910–14 | 10,089 | 100% | 97% | 97% | 88% | 2,598 |
| **All** | **267,260** | | | | | **68,706** |

How to read the table:
- **Firm** is low before the 1860s because early notices name the partners, not a style ("the Partnership between
  Seymour and Pittman").
- **Trade** is low before the 1810s because the trade comes after the place, with no "as", and the old long s is
  read as f.
- **London** counts a firm whose premises, read up to "dissolved", include a London house, even when a provincial
  one is printed first ("at Liverpool, and also in Castle-street, Holborn"). The metropolitan parishes of Surrey
  and Kent, and West Ham with its docks and Silvertown in Essex, count as London, as on the London industry map.
- **London unknown** (9–36% by decade) means the notice prints a street but no city or county ("of Mincing-lane").
  Most such notices are London. A street gazetteer would settle them: `industry_sites/london/curated_street_lines.tsv`
  is a start.

## Fixes of 21 December 2026

Found while tracing John Knight and Sons, soap makers (York Place, St George's in the East, 1852; Silvertown, 1884–88):
- A rejected address match ("of Soap and Candle Manufacturers, …") no longer swallows the address inside it
  ("at York-place, …"): addresses read rose from 200,734 to 221,635 notices.
- A firm printed where the partners usually are ("between us the undersigned, John Knight and Sons, so far as
  regards …") is read as the firm.
- London is judged on all the premises, not only the first; Essex's metropolitan parishes count; street names
  ("Edgware-road", "Tottenham Court-road", "Hayes-court") no longer read as outer Middlesex places. London notices
  rose from 62,835 to 68,706. Of the 6,947 notices whose London reading changed, the samples read were right except a
  handful where a partner's surname is an outer place (Hampton).

## Checks

**Against the Economist's digest, 1843–46.** These are the 3,782 partnership pairs matched in the pilot: two
independent OCRs of one notice, with the digest's fields parsed separately.
- **Partners.**
  - 2,804 notices have every digest surname among the parsed partners.
  - 337 differ by one letter of OCR (Brownhill / Brownbill).
  - In 222, the digest's surname is in the firm's name but not among the partners: the digest gave the firm's
    style, not the partners' names.
  - In 353, the digest gives a name the parser did not, mostly through slips in the digest's own fields.
  - In 66 (1.7%), no partners were parsed. This was measured before the last round of signature fixes below.
- **Trade.** Where both have one, the two agree in 3,109 of 3,334 (93%).

**By hand: 50 London records, 10 from each of the 1790s, 1820s, 1850s, 1880s and 1905–14** (in
`build/firms/parser_handcheck_sample.tsv`). These are the counts after the fixes the check prompted:

| Field | Right | Faults left |
|---|---|---|
| Partners | 46 / 50 | "Washington Jackson, jr." read without "jr."; partners of a Glasgow company read from a list of signatures and witnesses; one signature in capitals garbled ("O. MCK. MITCHEL.") |
| Firm, where printed | 36 / 37 | a later firm's name taken where the dissolved firm's was not printed |
| Trade | 45 / 50 usable | 3 missing (one printed before the address with no "as"); 2 cut short ("Sellers of Eau", for Eau de Prompsat); some with a place still attached ("Packers, in Great Saint Thomas-Apostle") |
| Address | 47 / 50 | missing where the notice gives only "London" in its dating line, or no place at all |
| London | 48 / 50 | the Glasgow Screw Steam Ship Company, "trading between Glasgow and London", is marked London; so is a New Orleans and Liverpool firm that "will transact business in London" |

**Faults the check found and fixed:**
- Firm names cut at an initial ("J. A" for J. A. Grob and Co.).
- Firms "in the name or firm of".
- Addresses after "carrying on business at".
- "Betwixt".
- Words broken at a line end ("sub- sisting").
- Signatures separated by commas.
- Retirements worded "as to the said" or "as regards".
- "London" taken from a notice's dating line.

**Firms in the sample include:**
- Charles Macintosh and Co., India rubber manufacturers, London and Manchester, 1858 (Thomas Hancock retiring);
- Horrockses, Miller and Co., cotton spinners, Preston, Manchester and Love Lane, 1888;
- the English Review, Ford Madox Hueffer and Arthur Marwood, 1909.

## What it is good for, and what it is not

- **It gives a London firm list with trades and addresses for 1789–1914**: 68,706 notices marked London, plus most
  of those marked unknown. Each notice names the partners and gives a date. That is a dated census of who traded what
  where, at the moment partnerships changed hands, and enough to build firm histories once notices are linked.
- **It is not a list of all firms.** Sole traders and companies that never published a dissolution are absent.
  Companies (limited, joint-stock) appear in other notice types (winding up, meetings), which come next.
- **Fields are by rule.** Where a field is missing or odd, the notice text is in the record. A Qwen pass could fill
  the 3–45% of trades and addresses the rules miss, and could read the people and firms in the free-text notices.

## Next

1. **Firm identity across notices.** First pass done: `LINKING.md`.
2. **Trades to the v5 industry concepts.** First pass done: `TRADES.md`.
3. **Addresses.** Settle the London-unknown notices with a street list, and link places as they were.
4. **People.** Run the person table and Wikidata reading (pilot method) over all London partners. Join partners to
   their bankruptcy notices.
5. **Company notices** (winding up, meetings): a second parser for limited companies.
