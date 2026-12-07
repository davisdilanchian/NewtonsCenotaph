# Newton's Cenotaph — 3D reconstruction

A to-scale 3D model of Étienne-Louis Boullée's *Cénotaphe de Newton* (1784), an unbuilt monument known only from his drawings. Built in Blender 5.0 and rendered with Cycles.

**[Walk through it in your browser](https://davisdilanchian.github.io/NewtonsCenotaph/)** (first-person, three.js).

The monument is its published 150 m, and the figures in the drawings measure about 130–180 m. Screens and games make large things look small, because a screen fills only a fraction of your view, so the page corrects for that with its camera: the walker, the visitors, the stone courses and the ground grain are drawn at a third of true size, which lowers the eye and slows the walk.

On a phone, turn to look and walk for real to move: the page feels each step and keeps you walking at your own pace for as long as the steps come. It goes full screen where the browser allows; on an iPhone, add it to the home screen for that. Elsewhere: WASD to walk, Shift to run, Space to jump, mouse to look, Esc to free the cursor, 1–8 to jump between places, R to reset, T to set the sun running and to stop it, [ and ] to change the field of view, M to turn the music on or off, Q to set the picture quality by hand. Without motion sensors, the on-screen stick and drag still work.

## Folder

| Path | What it is |
|---|---|
| `references/` | Boullée's six sheets from the Bibliothèque nationale de France, via Wikimedia Commons (public domain) |
| `model/newtons_cenotaph.blend` | Full scene: monument, 2,139 cypresses, landscape, cameras, sun and sky |
| `model/newtons_cenotaph.glb` | Monument + cypresses only, for other 3D apps (base colours only; the procedural stone textures stay in the .blend) |
| `renders/` | Final views, plus side-by-side and overlay comparisons with Boullée's plan and elevation |
| `scripts/build_scene.py` | Builds the whole scene from scratch. All dimensions live at the top of this file |
| `scripts/render_views.py` | Renders the cameras |
| `scripts/compare.py` | Makes the drawing-vs-render comparison images |
| `scripts/export_glb.py` | Writes the .glb |
| `scripts/export_web.py` | Writes the page's compressed monument, walk colliders and tree positions |
| `scripts/make_web_textures.py` | Generates the page's tiling stone, ground and foliage textures |
| `web/public/assets/constellations.json` | The painted figures on the vault, made by `web/tools/birth_sky.mjs` |
| `web/public/assets/music/` | The page's music (see Sound) |
| `web/public/assets/figures.webp` | The paper visitors, cut from the engraved plates by `web/tools/figures/`: `fetch.py` downloads the plates, `cutout.py` cuts each figure out of its plate (with the ground and trapped paper traced out by hand in `trace.json`), and `pack.py` prints them in one ink and packs the sheet |
| `web/tools/taper_bores.mjs` | Narrows the vault's bores to pinholes on the outside in the page's `monument.glb`; `scripts/build_scene.py` cuts the same cones on a rebuild |
| `web/` | The walkable page. `.github/workflows/pages.yml` builds and deploys it on every push to `web/` |
| `docs/dimensions.json` | The dimensions and tree counts the last build used |

## Rebuild

```bash
cd ~/Documents/NewtonsCenotaph
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P scripts/build_scene.py
/Applications/Blender.app/Contents/MacOS/Blender -b model/newtons_cenotaph.blend -P scripts/render_views.py -- --samples 128
/Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P scripts/compare.py
```

To run the page locally:

```bash
cd ~/Documents/NewtonsCenotaph/web
npm ci
npm run serve
```

It serves at http://localhost:8123/. Add `?debug` to expose the test hooks as `window.walk`.

A full render of all seven views takes about 25 minutes on the M3. `renders/interior_vault.png` is a capture of the page instead: light through bores this narrow is almost pitch dark to a path tracer, so Cycles shows a nearly black image. Use `--pct 40 --samples 24` for quick previews, and `--cams CAM_Hero_aerial` for one view.

## How the scale was set

The drawings used here carry no scale bar, and I found no figure from Boullée himself. Published descriptions give the sphere as about 150 m or 500 feet, so the model fixes it at **Ø150 m** and takes every other dimension from the drawings by proportion. As a check, the figures on sheet 03 are about 7.5–10 px tall against a 765 px sphere, which puts a 1.75 m person's sphere at 134–178 m.

- Elevation (sheet 03): 1 px = 0.196 m. Used for heights.
- Plan (sheet 01): 1 px = 0.3275 m. Used for radii and the tree rows.
- Section (sheet 04): shell thickness and the sunken sphere base. It agrees with the elevation within about 3%.

Origin is the sphere's axis at natural ground. The front (main stair, tunnel) faces −Y. Units are metres.

| Element | Dimension |
|---|---|
| Sphere | outer Ø150 m, inner Ø134 m (shell ≈ 8 m), centre 73.5 m above ground, top at 148.5 m |
| Ground terrace (platform) | Ø315 m, 5.5 m high |
| Main stair | 42 m wide, 92 risers of 0.06 units, set into the terrace edge |
| Drum (main cylinder) | Ø238 m wall, cornice Ø242 m, top at 46.5 m |
| Upper tier | Ø164 m wall, cornice Ø166 m, top at 64 m |
| Front opening in the drum | circular cut, ±42 wide at terrace level, ±74 under the cornice, peeling back the outer skin to a plain cylinder of radius 104, as the even shading in the drawings shows; the cornice runs across as a thin bridge |
| Front stair block | solid block against the upper tier, 79 m wide at the bridge, 21 m at the top, 21 m deep, with a flight of 292 risers of 0.06 units on each side and the small door at its foot |
| Passages | 3.9 units high and 4.4 wide, level with the terrace, along all four axes as the plan dots them: from the arch in the cylinder, and from the east, west and back of the drum, each about 100 units long |
| Floor | a raised floor at 14 units, with a square stepped dais to 18.6 units under the sarcophagus: 30 units across at its foot, 15 at its top, in 20 steps. Each passage climbs under it, as in the section, and comes up through the floor of a cross-shaped crypt beneath the sarcophagus. Each arm of the cross goes on over its flight to a doorway in that face of the dais, as the interior view draws it: four passages in, four doorways out |
| Vault openings | the sky over Woolsthorpe at Newton's birth: each star above the horizon is a cone cut by boolean through the shell, aimed at the sarcophagus: sized by its brightness where it opens into the void, and narrowing to a pinhole of 7 to 24 cm (the Moon 67 cm) on the outside, so the sphere reads as whole stone from the terraces. The page's mesh and `model/newtons_cenotaph.blend` have the cones and the four passages; the `.glb` beside it and `renders/` are from before them |

## The cypresses

Close-up, each band of trees in the plan is a **double, staggered row**. So there are ten rows in five bands, about 3 m apart along each row (measured by autocorrelation along each ring of the plan scan).

| Band | Row radii (m) | Trees |
|---|---|---|
| Upper tier | 78.6, 80.9 | 148 + 147 |
| Drum, inner | 101.2, 103.5 | 199 + 198 |
| Drum, outer | 108.7, 111.4 | 196 + 197 |
| Ground terrace, inner | 139.2, 141.8 | 263 + 264 |
| Ground terrace, outer | 147.0, 149.7 | 263 + 264 |
| **Total** | | **2,139** |

Each band stops at the front, where the stairs pass (±23° on the drum and ±24° on the terrace, measured from the plan). On the upper tier the trees stop at the edge of the stair block.

The trees are Italian cypress (*Cupressus sempervirens* 'Stricta'), 9.6–11.4 m tall, which matches the 10–11 m Boullée drew. Eight tree shapes are shared across the rows, each with its own random height, rotation and tint.

The extra cypresses along the reflecting basin are scenery I added. They are not part of Boullée's design or of the 2,139.

## Materials

Boullée designed this in 1784, before modern concrete, as cut stone. The model uses period-correct stone, not concrete:

- **Drum and terrace walls:** coursed limestone ashlar, about 2.6 × 1.3 m blocks with fine joints, as drawn on the elevation. Paris Lutetian limestone colour, with weathering.
- **Sphere, cornices, stairs, sculpture:** smooth dressed limestone, with faint vertical rain streaks on the sphere.
- **Terrace walks:** limestone paving on the ground terrace and gravel on the upper terraces. The trees stand in soil beds.
- **Inside the vault:** Boullée pierced the shell so daylight would show as stars. Here they are real bores through stone painted black, placed from the sky at Newton's birth, with the Moon as the largest opening. On the page, Ptolemy's constellations are painted round them in pale gold, with their Latin names.

If you want a concrete version, swap the `Limestone ashlar` and `Limestone dressed` materials in the .blend. The shapes don't change.

## Interpretation and limits

- The drawings don't fully agree with each other. Where they differed, I followed the elevation for heights and the plan for radii and tree rows.
- How deep the front bridge is can't be read from an elevation. It is modelled as the full width of the drum cornice.
- The front stairs are read as a solid block standing against the upper tier, not a V cut into it. A cut left the tier overhanging its own stairs, and the block fits the hatched band in front of the tier on the plan and the door at the foot of the trapezoid on the elevation.
- The drawings show no stair from the ground terrace up to the drum terrace, so the page has none. Its number keys jump there instead.
- The section (sheet 04) shows a long, low passage at terrace level, rising to the sarcophagus. I read it as cross-section through the east and west, with the elevation's arch as the front way in. Zoomed in, the section shows each passage running level, then climbing at about 30° just under the faces of the dais, parallel to them, to meet in a small room beneath the sarcophagus; the passages here do the same, by stairs, and so does the front way in, the elevation's arch, so the room is a crossing of four arms. The interior sheet shows a doorway in the dais, so the fourth arm leads out through one into the sphere, on the side away from the entrance. The stairs, the room and where the doorway faces are my reading.
- The painted constellations are my addition too: Ptolemy's 48, the figures Newton knew (the Argo still one ship), as stick figures from [d3-celestial](https://github.com/ofrohn/d3-celestial) (BSD-3-Clause). Each corner is a catalogue star moved back to 1643, so it lands on its opening; 33 of the 48 are above the horizon that night.
- The vault's stars are my addition to the idea: `web/tools/birth_sky.mjs` places them from the HYG catalogue for 25 Dec 1642 (Julian) at Woolsthorpe, corrected for proper motion and precession. No reliable source records the hour, so 2 a.m. is an assumption. South lies over the front.
- The inscription is my wording, after Newton's tomb in Westminster Abbey, which names him ISAACVS NEWTON and calls him HVMANI GENERIS DECVS: ISAACVS NEWTON / QVI NATVRAE LEGES PATEFECIT / HVMANI GENERIS DECVS. The sheet shows only three faint lines there, just under the shade of the cornice, and the inscription follows them: each line sits where its stroke does on the elevation and runs as long, in widely spaced capitals 1.1 m tall for the name and 0.9 m for the rest. On the page the letters are cut into the wall: the modelled letters are turned inside out, their sides and backs sunk 13 cm into the stone as the walls and floors of the cuts, and drawn through the wall's surface only where the letters open it. The wall behind them is lifted so they read dark on light.
- The oil lamps in the passages, in pairs facing across on iron sconces, are my addition: without them the middle of a passage is pitch dark. They are kept dim, so the eye has adjusted to the dark by the time it reaches the void.
- The drawings show the lions only as small dark shapes, so their pose and modelling are my reading. The brazier and small portal are simplified stand-ins.
- The visitors are paper cut-outs of Parisians from Boullée's own years, cut from the engraved plates of the *Galerie des Modes et Costumes Français* (1778–1787) and printed in one ink. They turn to face you, like figures cut from a print and propped up, and move like paper puppets: rocking from foot to foot, the sheet flipping over to face the way they go. They are there for scale, not as a claim about who would have come. Each goes its own way (see `web/src/visitors.js`): it picks somewhere nearby to go, along the basin, up the stair, round the terraces, through the passages into the sphere and up the dais, walks there keeping to the right and stepping round whoever is in the way, stops to look, falls into talk with whoever is standing there, and moves on. Some come in pairs and keep together. They bow when you come up to them and stand aside to let you by. The sun throws each one's outline on the ground.
- The interior galleries shown in the section, inside the drum, are not modelled. The drum is solid.
- Seen from a few metres away, the cypress foliage looks lumpy. It reads well from the normal viewing distances.
- The landscape (meadow, hills, woodland, basin, allée) is invented scenery.

## Lighting on the page

Nothing inside is painted on. The sun moves across the sky, and everything it does comes from the geometry:

- **Sun:** one light with a shadow map outdoors and in the passages.
- **Columns inside:** each bore is aimed at the sarcophagus, so its column stays fixed and all of them meet there. Only their strength changes: the sky keeps each faintly lit, and sunlight adds to it as the sun nears the bore's line, losing a share at every bounce off the wall. See `web/src/sunshafts.js`. The columns are drawn with the exact length of the view ray inside them.
- **Sky light inside the sphere:** the form factor from every bore to every vertex, plus the exact interreflection for a closed sphere. With the vault painted black, almost all of that bounce comes off the floor and the tomb.
- **Sky light and bounce elsewhere:** path traced in Cycles into the vertices by `scripts/export_web.py`. The bounce is baked from a midday sun, so it doesn't move with the sun.
- **Nothing pops in:** the columns and pinholes fade up over a second and a half as you arrive, the sun's shadows are redrawn whenever it has moved a hundredth of a degree, several times a second, and each tree hands over from one detail level to the next across a band of distance in a fine dither, never in one frame.
- **The picture:** the scene is drawn into a floating-point image, so a flame, a star or the sky can be brighter than white, and that brightness spreads a little into what is round it. One last pass sets the exposure, darkens the corners slightly and adds a grain finer than a grey level, which keeps the dark vault from banding. See `web/src/post.js`.
- **Keeping it quick, on whatever it runs on:** nothing is assumed about the machine. There are four levels of picture, from a phone or a laptop with no graphics chip up to a desktop card. The page guesses one from what the browser says of the hardware, then watches its own frame rate: it steps down as soon as it can't hold 45 frames a second, and tries a step up only after a long steady run. The lowest level draws straight to the screen at reduced sharpness, with a small shadow image, no reflection in the basin (the water shows the sky's colour) and fewer of the finest trees and columns of light. At every level only the cypresses in view are drawn, in four levels of detail, with shadows from one coarse copy. Q, or the button in the corner, sets the level by hand; `?q=0` to `?q=3` forces one.
- **The lamps:** their light on the stone is worked out in the page at every corner of the passages, which are cut finer for it, by distance and facing, with a little thrown back off the other walls. The bake's corners there were too few to hold a lamp's pool of light.
- **Exposure:** one fixed value everywhere, so nothing changes as you cross a threshold. The interior and passages are set to the level the eye would settle at, a fixed multiple of the computed light.

## Sound

Every footstep is synthesised for what is underfoot (limestone, the gravel walks, or the meadow) and played through the echo of the space you're in: open air, a stone passage 4.4 m wide with its flutter between the walls, or the sphere, whose long echo gathers back to the middle. The echoes are computed in the page from each room's size; see `web/src/sound.js`. On a phone, each real step you take makes one footfall.

The music is the opening of Haydn's *The Creation* (1798): "The Representation of Chaos" and "In the beginning", where the chorus sings "and there was light". Alexander Pope's epitaph for Newton turns the same verse: "Nature and Nature's laws lay hid in night; God said, Let Newton be! and all was light." The recording is by St Matthew's Choir, conducted by Phiroz Dalal, released into the public domain ([Wikimedia Commons](https://commons.wikimedia.org/wiki/File:Haydn_-_The_Creation_(Dalal)_-_1_The_Representation_of_Chaos.oga), from archive.org). The two movements are joined and converted to AAC for the page.

## Sources

- Boullée's drawings, BnF Département des Estampes, digitised as `btv1b7701015b`. Files on [Wikimedia Commons](https://commons.wikimedia.org/w/index.php?search=Boull%C3%A9e+C%C3%A9notaphe+de+Newton&ns6=1)
- [Étienne-Louis Boullée — Wikipedia](https://en.wikipedia.org/wiki/%C3%89tienne-Louis_Boull%C3%A9e)
- [Numéro Cinq: Visit Boullée's Cenotaph for Sir Isaac Newton](https://numerocinqmagazine.com/2016/11/24/visit-etienne-louis-boullees-cenotaph-sir-isaac-newton-gary-garvin/)
- [The Marginalian on the cenotaph](https://www.themarginalian.org/2021/03/18/etienne-louis-boullee-newton-cenotaph/)
- [UT Pictura18: perspective elevation record](https://utpictura18.univ-amu.fr/en/notice/10256-newton-cenotaph-project-perspective-elevation-etienne-louis-boullee)

The page uses [three.js](https://threejs.org/) (MIT), [three-mesh-bvh](https://github.com/gkjohnson/three-mesh-bvh) (MIT) and Draco (Apache-2.0). The visitors are cut from eleven plates of the *Galerie des Modes et Costumes Français* in the [Rijksmuseum](https://www.rijksmuseum.nl/) (CC0, via Wikimedia Commons; listed in `web/tools/figures/plates.json`). The star catalogue is [HYG v4.1](https://github.com/astronexus/HYG-Database) (CC BY-SA 4.0), and the constellation figures are from d3-celestial (BSD-3-Clause, © 2015 Olaf Frohn; licence in `web/public/assets/constellations.LICENSE.txt`).

Built 2026-10-25.
