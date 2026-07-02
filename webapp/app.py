"""OpenEnvelope dashboard.

Run from the project root:
  python -m webapp.app
"""

from __future__ import annotations

from flask import Flask, abort, render_template

from evaluator.profile_store import load_all_profiles
from evaluator.scoring import DEFAULT_THRESHOLDS, routing_policy
from taskpacks.schema import Role, Tier

app = Flask(__name__, template_folder="templates", static_folder="static")

THRESHOLDS = {t.value: v for t, v in DEFAULT_THRESHOLDS.items()}
TIERS = [t.value for t in Tier]
ROLES = [r.value for r in Role]


def _latest_per_worker(profiles):
    """Keep only the most-recent run per worker name (files are sorted oldest-first)."""
    seen: dict = {}
    for p in profiles:
        seen[p.worker] = p
    return list(seen.values())


@app.route("/")
def index():
    profiles = _latest_per_worker(load_all_profiles())
    routing = routing_policy(profiles) if profiles else {t: None for t in TIERS}
    pack_info = (profiles[0].pack_name, profiles[0].pack_version) if profiles else ("coding", "0.1.0")
    return render_template(
        "index.html",
        profiles=profiles,
        routing=routing,
        tiers=TIERS,
        roles=ROLES,
        thresholds=THRESHOLDS,
        pack_name=pack_info[0],
        pack_version=pack_info[1],
    )


@app.route("/worker/<path:worker_name>")
def worker(worker_name):
    matches = [p for p in load_all_profiles() if p.worker == worker_name]
    profile = matches[-1] if matches else None
    if profile is None:
        abort(404)
    return render_template(
        "worker.html",
        profile=profile,
        tiers=TIERS,
        roles=ROLES,
        thresholds=THRESHOLDS,
    )


@app.route("/api/profiles")
def api_profiles():
    import dataclasses, json
    from enum import Enum
    profiles = load_all_profiles()
    def enc(o):
        if isinstance(o, Enum): return o.value
        raise TypeError
    return app.response_class(
        json.dumps([dataclasses.asdict(p) for p in profiles], default=enc),
        mimetype="application/json",
    )


if __name__ == "__main__":
    app.run(debug=True, port=5050)
