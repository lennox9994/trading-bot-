"""The research journal: one JSON file per tested hypothesis in journal/.

Agents never message each other; each handoff is a file (paper, Section II-F).
The journal is also the trial count N that the selection-bias gate (gate 7)
needs: every hypothesis ever tested counts, passed or failed.
"""
import datetime as dt, glob, json, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
JOURNAL = os.path.join(ROOT, "journal")
REGISTRY = os.path.join(ROOT, "registry", "approved.json")
SEED = os.path.join(JOURNAL, "_seed.json")

# Variance of the daily Sharpe ratio across a family of tested strategies
# (gates.family_sr_var on dip_3x, the wider of the two live families).
SR_VAR = 9.96e-05

STAGES = ["backtest", "paper", "pilot", "scale"]     # promotion ladder (paper, Fig. 4)


def now():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def records():
    out = []
    for f in sorted(glob.glob(os.path.join(JOURNAL, "H-*.json"))):
        with open(f) as fh:
            out.append(json.load(fh))
    return out


def n_trials_to_date():
    """Strategies tested before the journal existed, plus every journal record."""
    with open(SEED) as f:
        seed = json.load(f)["n_trials_before_journal"]
    return seed + len(records())


def next_id():
    ids = [int(r["id"].split("-")[1]) for r in records()]
    for f in glob.glob(os.path.join(ROOT, "strategies", "H-*.py")):
        ids.append(int(os.path.basename(f)[2:6]))
    return f"H-{max(ids, default=0) + 1:04d}"


def write(rec):
    path = os.path.join(JOURNAL, f"{rec['id']}.json")
    if os.path.exists(path):
        raise FileExistsError(f"{path} exists: no idea is tested twice (use a new id for a new variant)")
    with open(path, "w") as f:
        json.dump(rec, f, indent=1)
        f.write("\n")
    return path


def registry():
    with open(REGISTRY) as f:
        return json.load(f)


def save_registry(reg):
    with open(REGISTRY, "w") as f:
        json.dump(reg, f, indent=1)
        f.write("\n")
