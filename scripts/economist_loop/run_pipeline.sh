set -e
cd /mnt/data/jic823/ghost_acres/worktrees/economist-parse
R=/mnt/data/jic823/ghost_acres/worktrees/economist-parse/build/economist_loop/ocr_plus
python3 scripts/parse_economist.py --ocr-root $R
python3 scripts/link_economist_places.py
python3 scripts/economist_name_candidates.py
python3 scripts/parse_economist_articles.py --ocr-root $R
python3 scripts/tag_economist_articles.py
# firms: the Economist's Gazette lists -> Gazette notices -> firms (firm ids kept by the register)
python3 scripts/firms_economist_digest.py
python3 scripts/firms_economist_tags.py
python3 scripts/firms_link_notices.py
python3 scripts/firms_directory_1895.py
python3 scripts/firms_os_works.py
python3 scripts/build_economist_site.py --ocr-root $R ${PAGEFIND:-}
# sitemaps for Search Console, from the pages just built (jimclifford.ca/the_economist/sitemap.xml)
python3 scripts/build_economist_sitemap.py build/economist_sites
