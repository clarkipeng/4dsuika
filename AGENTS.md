# Agent notes

- Build and run on macOS: `make build`, `make run` (Homebrew deps are installed); the browser build is `make web` (`docs/web.md`).
- CI builds the Windows and macOS zips on every push to `main` and every PR.
  A `v*` tag publishes them as a GitHub release (`build.yml`), and an itch push does the same by hand: both reach players, so neither happens without the PI's word.
- The 4D design contract is `docs/4D.md`: it wins over any task prompt, and a change it needs lands in the same PR.
- Several agents work in parallel worktrees.
  Land work through a PR into `main` with the build green and a rebase right before merge.
