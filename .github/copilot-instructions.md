## Project layout

- This repository contains two entry points for Gate of the Abyss:
  - `main.py` and `src/` are the desktop Pygame implementation.
  - `web/main.py` and `web/src/` are the Pygbag browser implementation.
- Keep behavior and controls in sync across desktop and browser builds. When changing gameplay in shared concepts such as campaign state, player actions, inventory, saves, AI, UI text, or audio, update both implementations and their relevant tests.
- Core modules cover `src/campaign.py` for acts and objectives, `src/entities.py` for players/enemies/projectiles, `src/items.py` for inventory and loot, `src/save.py` for JSON saves, and `src/ui.py` for HUD and menus.

## Build and test commands

- Install dependencies from the repository root:
  - `python -m pip install -r requirements.txt`
- Run the full test suite from the repository root:
  - `python -m pytest`
- Run one test from the repository root:
  - `python -m pytest tests/test_core.py::test_name`
- Before rebuilding the browser game on Windows, set UTF-8:
  - `$env:PYTHONUTF8 = '1'`
- Build Pygbag from the `web/` directory:
  - `python -m pygbag --build --PYBUILD 3.12 --template default.tmpl .`
- Serve and inspect the generated build over HTTP, not with `file://`:
  - `python -m http.server 8765 --directory build/web`
  - Open `http://127.0.0.1:8765`

## Browser and asset conventions

- Do not use runtime CDN dependencies for browser assets. Bundle BrowserFS, fonts, images, and audio files locally and verify the generated `web/build/web` output contains them.
- Use project-local audio in the browser. Pygbag does not play MIDI directly; preserve both the source MIDI and a rendered OGG when adding or changing music.
- Keep CJK text readable in the browser. Use the bundled `NotoSansSC.ttf` resources rather than a Windows-only `SysFont` or an assumed system font.
- After rebuilding, check the browser page in HTTP mode. Do not report success unless the rebuilt entry page, assets, and changed behavior were actually reloaded and verified.

## Gameplay correctness and regression tests

- Preserve the intended starting state unless the request explicitly changes it: new games begin in Act 1, and opening encounters must not make the wrong NPC or objective unreachable.
- Campaign interactions must be implemented and tested from start to completion: nearby interaction prompts, `E` behavior, enemy spacing and visibility, objective gating, boss transitions, and portal progression.
- Assistant AI must use the dungeon walkability map for real navigation. Keep it from crossing walls, recover when stuck, maintain a useful distance for its class, and avoid broad teleporting or repeated respawning fixes.
- Before changing an inventory interaction, account for left/right click behavior, random discard, item selection, floor drops, walkable drop locations, and picking loot back up.
- For save/load changes, preserve campaign progress and player state consistently across desktop and web. Update save/version migration logic and tests for new fields and legacy values.
- Developer testing mode must remain opt-in and clearly separate from normal play. Preserve the `F10` behavior and test unlimited currency, potion reuse, strong test equipment, HUD/shop feedback, and clean reversion when disabled.

