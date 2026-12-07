# Contributing

## Where changes go

| Part | Where to change it |
|---|---|
| Everything outside `map/` | this repository |
| `map/` | the [MAP repository](https://codebase.helmholtz.cloud/hmc/hmc-hub-health/imaging-dataset-provenance-schema) |

## Maintaining `map/`

`map/` is a git subtree of the MAP repository: a copy that is updated from there. Do not edit `map/` in this
repository. Local changes conflict with the next update or are lost.

### Updating

The `map-sync` job in [.gitlab-ci.yml](.gitlab-ci.yml) does this on a schedule: when MAP has changed, it opens a
merge request. To update by hand, run on a new branch, from the repository root, with no uncommitted changes:

```bash
git subtree pull --prefix=map \
  https://codebase.helmholtz.cloud/hmc/hmc-hub-health/imaging-dataset-provenance-schema.git main --squash
```

- Always use `--squash`. Mixing squashed and unsquashed updates of the same subtree breaks later updates.
- Merge the merge request with a merge commit or fast-forward, **never squashed**: `git subtree` finds the last
  update by the squash commit it added, and a squashed merge request loses it.
- Once MAP tags its releases, pull a tag (e.g., `v1.0`) instead of `main`, here and in `MAP_REF` of the
  `map-sync` job, so that `map/` is at a known version.

### Sending a fix to MAP

Make the change in the MAP repository and update `map/` from there. If a change was made in `map/` after all, put
it in commits that touch only `map/` and send it to the MAP repository as a branch, then open a merge request there:

```bash
git subtree push --prefix=map \
  https://codebase.helmholtz.cloud/hmc/hmc-hub-health/imaging-dataset-provenance-schema.git my-fix-branch
```
