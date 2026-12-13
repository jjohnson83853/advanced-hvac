# Advanced HVAC — Home Assistant blueprints

Blueprint deliverables and their permanent tests live in this repository.
Home Assistant Core is a reference/test engine only; do not vendor it here.

## Shared Python environment (all blueprint repos)

One shared venv serves every blueprint repository, so a new repo needs no
new environment:

- Location: `~/.venvs/homeassistant-blueprints` (Python 3.14.7, via uv)
- This repo: `.venv` is a symlink to the shared venv.
- New blueprint repo: `ln -s ~/.venvs/homeassistant-blueprints <repo>/.venv`
- Core checkout (`~/projects/default/homeassistant-core`) also symlinks `.venv`
  to the same shared venv; the editable `homeassistant` install resolves there.

Contents: editable Core + `packages/pytest-homeassistant` +
`requirements_test.txt` from the Core checkout, plus the extra pinned deps in
`requirements-blueprint-extra.txt` (needed by Core's component test conftest
and the `mobile_app`/`stream`/`conversation` import chain).

Rebuild recipe (from any directory):

    uv venv --python 3.14 ~/.venvs/homeassistant-blueprints
    VIRTUAL_ENV=~/.venvs/homeassistant-blueprints uv pip install \
      -e ~/projects/default/homeassistant-core \
      -e ~/projects/default/homeassistant-core/packages/pytest-homeassistant \
      -r ~/projects/default/homeassistant-core/requirements_test.txt \
      -r requirements-blueprint-extra.txt
    cd ~/projects/default/homeassistant-core && \
      .venv/bin/python -m script.translations develop --all

Note: the full `requirements_all.txt` all-integrations set is intentionally
not installed; add pinned deps per exercised integration instead.

## Verify

    cd ~/projects/default/homeassistant-core
    .venv/bin/python -m pytest \
      tests/components/blueprint/test_default_blueprints.py \
      tests/components/automation/test_blueprint.py -q

Verified 2026-12-13: 3 passed. This proves validation + isolated runtime
execution only; frontend import UX and physical devices need a live smoke test.

Skill guidance: `homeassistant-blueprints` (in `~/.omp/agent/skills/`).
