# Agent notes

- Build and run on macOS: `make build`, `make run` (Homebrew deps are installed). Windows/macOS release builds run in GitHub Actions only on `v*` tags; never create a tag or a release, that publishes to players.
- The 4D design contract is `docs/4D.md`; it wins over any task prompt. Change it in the same PR when implementation forces a change.
- Several students work in parallel worktrees. Land work through a PR into `main` with the build green, screenshots in the PR, and a rebase right before merge.
- After a merge the PI should see, the PI's Mac play copy is rebuilt: `~/4dsuika-play` on the Mac, `git pull && make build`, then a headless smoke (`./build/4d_game.app/Contents/MacOS/4d_game --headless --mute --demo 6 --seconds 1 --fps 10 --size 640x400 --no-ui --record /tmp/4ds-smoke`, exit 0 and 10 frames), both through `~/.agentworld/bin/heavy`. Agents that can't reach the Mac ask the steward to run it.
- Ask another student something with `agentworld send <agent> "<message>"`.
