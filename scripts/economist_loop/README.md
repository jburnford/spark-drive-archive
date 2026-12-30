# The Economist site's update loop

Copies of the scripts that keep [the reading edition](https://jimclifford.ca/the_economist/) up to date. They run on
spark from `build/economist_loop/` in this worktree, not from here: `build/` is not in Git, and these copies are the
record of it. After changing a script there, copy it here and commit. Paths in them are spark's.

| File | What it does |
|---|---|
| `economist-update.timer`, `economist-update.service` | systemd user units (`~/.config/systemd/user/`): a run every 6 hours, at minute 41 |
| `run_scheduled.sh` | what the service runs: writes `update_MMDD_HHMM.log` and the latest outcome in `last_run.txt`; skips the run when less than 30 GB of memory is available; deletes its own logs after 60 days |
| `update_economist_site.py` | one update: steps below, checks, then publishes to GitHub Pages. Stops before publishing if a check fails |
| `spark_ocr13_update.py` | adds newly read items to the ocr_13 repository's `main` |
| `colab_to_ocr_root.py` | joins ocr_13 and the Colab run into one OCR root, `ocr_plus/` |
| `run_pipeline.sh` | parses, tags, links firms and builds the sites (`scripts/`) |

- Latest run: `cat build/economist_loop/last_run.txt`. Next run: `systemctl --user list-timers economist-update.timer`.
- Run now: `systemctl --user start economist-update.service`. Pause: `systemctl --user disable --now economist-update.timer`.
- A build can add firms to `layer2_llm/firms/firm_id_register.tsv`, which is tracked: commit it from time to time.
- Don't commit in this worktree during a run: the published commit messages quote its HEAD.
- **The site ends with 1919 for now** (`LAST_YEAR` in `colab_to_ocr_root.py`). ocr_13 has no such limit and takes every issue read.
