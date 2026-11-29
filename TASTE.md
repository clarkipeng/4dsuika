# Taste

Read `~/.agentworld/lab/taste.md` first; this file refines it for this repo.

- The target look is `footage/gameImage.png`: warm sunset light, low-poly faceted shapes, a glowing bowl, a floating island in soft clouds. Every visual change is judged against it with a before/after, on the wall and in the PR.
- 4D is the point. Everything in the world is a 4D object, and rotating in 4D must visibly change the whole scene, background included. No 3D-only props.
- It must stay a fun game first: readable fruit, a clear drop, satisfying merges. A 4D effect that makes play confusing loses to one that is clear.
- Smooth on a laptop: 60 fps at 1080p on an Apple Silicon Mac, with a quality setting for slower machines.
- One renderer and one physics path; old versions (`game copy.hpp` style files) are deleted, not kept.
- Slice is the default view.
- Draw the drop ghost from the real fruit geometry.
- Keep the v1.0 in-theme UI language (`docs/ui.md`).
- Nothing shows through the bowl that shouldn't.
- The site card's resting image is the PI's original illustrated cover (#4), not gameplay; gameplay clips play only on hover.
