# Releasing PromptForge AI

Releases are cut from GitHub Releases. From v0.8.0, publishing a
GitHub Release also publishes the same version to PyPI — automatically,
via **Trusted Publishing (OIDC)**: no PyPI API token exists anywhere in
this repo, and none should ever be created for it.

## The pipeline

`.github/workflows/publish.yml` runs on `release: published`:

1. **build** job — `python -m build` produces the sdist and wheel,
   `twine check` validates the metadata, artefacts are handed over.
2. **publish** job — runs in the `pypi` GitHub environment with
   `id-token: write`; `pypa/gh-action-pypi-publish` exchanges the OIDC
   token with PyPI and uploads.

## The one maintainer step (PyPI side)

> **Status: done (2026-12-05).** The Trusted Publisher below is
> registered, the v0.9.1 release ran the workflow end-to-end green,
> and the package is live at
> <https://pypi.org/project/promptforge-video/>. This section stays as
> the record of how it was set up (and how to redo it for a new repo).

Trusted Publishing needs a one-time registration on PyPI. This is the
only step that needs the maintainer's own PyPI account — it cannot be
done from CI or by a contributor:

1. Create an account at <https://pypi.org/account/register/> (enable
   2FA; PyPI requires it for publishers).
2. Open <https://pypi.org/manage/account/publishing/> and add a
   **pending** Trusted Publisher (this works before the project exists
   on PyPI — the first successful workflow run creates it).
3. Fill the form with exactly these values:

   | Field | Value |
   |---|---|
   | PyPI project name | `promptforge-video` |
   | Owner | `lis022892-dot` |
   | Repository name | `promptforge-ai` |
   | Workflow name | `publish.yml` |
   | Environment name | `pypi` |

4. In this repo, check **Settings → Environments → pypi** exists
   (the publish job references it; create it empty if GitHub has not
   created it automatically — no secrets go in it).

After that, every future release is: bump the version, tag, publish
the GitHub Release — the workflow does the rest.

## Cutting a release (checklist)

1. Bump `version` in `pyproject.toml`, `__version__` in
   `src/promptforge/__init__.py`, and both `version` fields in
   `server.json` (tests pin them together).
2. Add the `CHANGELOG.md` entry; update `docs/ROADMAP.md`.
3. Run the full test suite and `promptforge eval` — both must be green.
4. Build locally once: `python -m build && twine check dist/*`, and
   smoke-test the wheel in a clean virtualenv.
5. Push, wait for CI, then create the GitHub Release with tag
   `v<version>` — publishing it triggers the PyPI upload.
6. Verify: `pip install promptforge-video==<version>` in a scratch venv
   and <https://pypi.org/project/promptforge-video/> shows the release.

## Notes

- **TestPyPI rehearsal**: to rehearse without touching the real index,
  register the same Trusted Publisher on <https://test.pypi.org> and
  add `repository-url: https://test.pypi.org/legacy/` to the publish
  step in a throwaway branch. Never rehearse on the real project name
  with a version you intend to reuse — PyPI filenames are immutable.
- A failed PyPI upload for a version can never be re-uploaded under
  the same version number; bump and re-release instead.
- The MCP Registry submission (see `docs/MCP.md`) becomes possible as
  soon as the first PyPI release is live, because the registry
  verifies package ownership against PyPI.
