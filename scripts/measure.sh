#!/usr/bin/env sh
set -eu

snapshot_dir=$(mktemp -d)
trap 'rm -rf "$snapshot_dir"' EXIT
base_revision=mvp
refactor_revision=59f1b0f
final_revision=${1:-HEAD}
probe='parallel_requests or sorts_by_instant or rejects_whitespace or rejects_unknown_filter'

git show "$base_revision:tests/test_mvp.py" > "$snapshot_dir/test_mvp.py"

for revision in "$base_revision" "$refactor_revision" "$final_revision"; do
    checkout=$(mktemp -d "$snapshot_dir/snapshot.XXXXXX")
    git archive "$revision" -o "$checkout/source.tar"
    tar -xf "$checkout/source.tar" -C "$checkout"
    cp "$snapshot_dir/test_mvp.py" tests/test_contract.py "$checkout/tests/"
    (
        cd "$checkout"
        printf '\n=== %s ===\n' "$revision"
        radon cc -s -a roomslot
        radon raw -s roomslot
        python -m coverage run --branch --source=roomslot -m pytest -q tests/test_mvp.py
        python -m coverage report --precision=1
        status=0
        python -m pytest -q --tb=line tests/test_contract.py -k "$probe" || status=$?
        if [ "$status" -gt 1 ]; then
            exit "$status"
        fi
    )
done
