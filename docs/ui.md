# UI system

One visual system for every 2D screen (menus, HUD, overlays): *sunset facets*, taken from the low-poly island at dusk. It brings back the v1.0 look (dark translucent plum panels with a thin gold edge, cut corners, the sunset triangle ribbon, a gold primary bar) on top of the layout, icons, motion and readability of the UI kit (#49). A cream "glazed ceramic" pass (#49–#53) read as off-theme next to the scene and was replaced.

## Pieces

- **Type.** Fredoka (SIL OFL, `resources/fonts/Fredoka-OFL.txt`), a round, bubbly face that goes with the fruit icons (static SemiBold and Bold instances cut from the variable font with fonttools): SemiBold for body text (`TextRenderer::Body`, baked at 64 px), Bold for titles, numbers and buttons (`TextRenderer::Display`, 128 px). Glyphs live in one mipmapped atlas per face, so text stays crisp from 720p to 4K. Text `scale` is relative to a nominal 24 px font.
- **Shapes.** `TextRenderer::Shape(UiShape)` draws antialiased signed-distance shapes (`resources/shaders/ui_shape.*`): rects and rings with their top-left and bottom-right corners chamfered (circles stay round), capsules, arc rings, rounded triangles, each with a vertical gradient and an optional large feather for soft shadows.
- **Palette** (`src/4d_game/ui_kit.hpp`, namespace `ui`): dusk plum panels (`kGlaze` → `kGlaze2`, drawn at `kPanelAlpha` 0.88 so the sunset shows through) with a gold edge (`kEdge`), sun-gold headings (`kTerracotta`), cream body text (`kInk`) and warm muted secondary text (`kClayDeep`), separators and tracks in `kClay`, button feet in `kFoot`, a gold bar for the primary action (`kGoldTop` → `kGoldBottom` with a `kGoldFoot` lip) with dark text on it (`kOnGold`), cream text with a soft shadow over the scene (`textOnScene`). The w axis keeps its two ends: `kWNeg` coral and `kWPos` sky.
- **Surfaces.** `glazePanel` (translucent plum panel, gold edge, soft shadow), `facetRibbon` (the strip of sunset triangles under every title), `pill` buttons in four tones (Primary gold, Secondary plum with a gold edge that brightens on hover, Ghost, Dark), each with a lit facet across its upper half, `keycap` (cream key, dark letters), `iconButton`. All text pairs pass WCAG AA over the brightest sky (cream 10:1, gold 7:1, muted 6:1, dark on gold 7:1).
- **Fruit icons.** Eleven 128 px transparent images of approved faceted low-poly art, one per `Fruit`, `resources/icons/fruit_NN_name.png` (NN is the `Fruit` enum value; `docs/img/icons-sheet.png` shows them together). The art fills about 80% of its square (the opaque extent measured over all eleven), so `Game::DrawFruitIcon` draws one `kIconSpan * r` wide (2.5) with a faint shadow wherever a fruit type is shown: the evolution wheel, the w rail and the game-over summary. `TextRenderer::LoadImage` reads them (vendored `includes/stb_image.h`, premultiplied, mipmapped).
- **Icons.** `ui::icon` draws 16 line icons from shapes (play, pause, restart, gear, home, help, book, quit, eye, slice, keys, back, camera, sound, close, star). Buttons lead with an icon.
- **Motion.** Every state change moves: menu cards rise with a slight overshoot (`easeOutBack`), rows ease in one after another, the focus ring slides between rows and breathes, hover lifts a button and a press sinks it, the backdrop dim eases in, the game-over score counts up and a new best pops. Helpers: `easeOutCubic`, `easeOutBack`, `approach` (frame-rate independent). The menu owns its clock in `Menu::draw(…, dt)`, so animations also run in headless captures.

## Screens

- **Title:** the title, its 4D badge and ribbon, and the buttons sit on a plum panel left of the bowl: Play (gold), then How to play, Settings and Quit as full-width rows. Every key is listed in How to play.
- **Pause:** score and best, Resume (gold), Restart, How to play, Settings, Menu.
- **Game over:** "Bowl overflowed!", the score counting up, a new-best badge or the best to beat, the biggest fruit, merges and best combo, then Play again (gold, also **R**), Menu and Settings. The best score is saved in `~/.4dsuika-best` (native builds).
- **Settings:** grouped under Picture, 4D (Slice rings and Outline, both off by default, View, W track, lane snap) and Sound; values change with ←/→ or a click on the arrows.
- **In-game HUD:** information sits where the eyes are (on the bowl and the drop line), not in the corners.
  - Top left, one compact score card: the score (counts up and pops), a star and the best, and a thin gold bar from the score to the best. The combo is a gold `×N` pill on the score row, always in the same place, so nothing shifts.
  - No label beside the held fruit: the fruit in hand and the evolution wheel (held fruit ringed) already say what it is, so the sky above the bowl stays clear. There is no "next" card: the fruit in hand is the one that drops.
  - Bottom right: the evolution wheel, a ring dial peeking in from the corner (centre 14u past the screen corner, outer radius 186u, hub 106u, icons on a 148u orbit). Twelve equal 30 degree slots: Cherry..Watermelon clockwise, then one empty slot as the break. The wheel turns (eased, 11/s, shortest arc, frame-rate independent) so the held fruit sits at 210 degrees (screen angles, y down), ringed in cream and gold, a bright gold arrow at 225 degrees, and the fruit it merges into at 240, both fully on screen; the neighbours peek in at the bottom and right edges. Icons stay upright. Tangent chevrons mark each merge, none across the break. The w rail reserves the wheel's bottom footprint (175u) on the right as it reserves the slice dial and Home pill on the left.
  - Top right: three round icon buttons (view, how to play, pause); names and keys are in their tooltips. Clicking a HUD button never drops a fruit.
  - Bottom: the w rail, about the bowl's width and centred under it (see `docs/4D.md`); bottom-left a corner group of the slice dial and, while off home, a Home pill with its H key; the tutorial coach panel above the rail.
  - Fruit just off the slice wear a `+0.3` / `-0.3` tag (its distance in w) (on the dotted ring when Slice rings is on), for the three nearest.
  - Danger: a pulsing red dashed glow on the bowl's rim with an "Almost full" label on the rim, instead of a banner at the top of the screen.
  - **F3** shows debug info (perf, view, tilt, offset and the axis gizmo); nothing debug shows otherwise.
  - Text is at least about 14 px at 1080p.
- **How to play:** keycaps in two columns grouped by Play, Turn into 4D, View and extras, then "What you see" (the cue samples that are on: the ghost, with its outline while Outline is on, plus the dots and band while Slice rings is on). From the title it also has "Start the tutorial". **?** opens it from any screen.

## Sound and pointer

- Samples: drop (`click.wav`), merge thud (`drop.wav`), lose (`game_over.wav`), music (`theme.ogg`). `src/4d_game/synth.hpp` builds the rest in memory at start: a soft tick when focus moves, a wooden tock on press, a blip when a value changes, a marimba merge chime per fruit on a pentatonic ladder (small fruit high, big fruit low and fuller; a running combo climbs a step per merge, up to three), and a rising arpeggio after the lose sound on a new best. All follow Settings > Sound and the effects volume.
- The pointer turns into a hand over anything clickable (menu rows, HUD buttons, the coach panel's skip).

Keyboard: ↑/↓ move between lines, ←/→ move within a line of buttons or change a value, Enter or Space selects, Esc goes back. Mouse: hover highlights, click selects.
