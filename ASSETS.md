# Woodland Lab artwork

The game code and original Woodland Lab sprites use the repository’s MIT license. The Kenney sheets retain their CC0 dedications, including the four Tiny Town terrain cells repacked into the default atlas. Copies of the creator’s license notices are shipped beside the packed PNGs.

| Bundled artwork | Creator | Version and license | Use |
| --- | --- | --- | --- |
| [Woodland wildlife](woodland/artwork/wildlife.png) | Woodland Lab | MIT | Creatures, living patches, trees, rocks and flowers |
| [Founder species](woodland/artwork/founder-species.png) | Woodland Lab | MIT | Meadow hare, bramble boar and lantern slug |
| [Amberleaf](woodland/artwork/amberleaf.png) | Woodland Lab | MIT | Rooted producer in wetlands |
| [Field species](woodland/artwork/field-species.png) | Woodland Lab | MIT | Drake and thornbush sprites |
| [Tiny Town](https://kenney.nl/assets/tiny-town) | Kenney | 1.1, CC0 1.0 | Ground and ferns in default atlas cells 18–21, indexed from zero |
| [Tiny Dungeon](https://kenney.nl/assets/tiny-dungeon) | Kenney | 1.0, CC0 1.0 | Earlier sprite pack retained for custom atlases |
| [1-Bit Pack](https://kenney.nl/assets/1-bit-pack) | Kenney | CC0 1.0 | Earlier sprite pack retained for custom atlases |

The packed PNGs and original notices are under [woodland/artwork](woodland/artwork/). The Kenney binaries came from the [Kenney CC0 mirror](https://github.com/bill2432/kenney-2d-mirror), after confirming the creator and license inside each archive. The applicable dedication is [CC0 1.0 Universal](https://creativecommons.org/publicdomain/zero/1.0/).

The search also looked at [0x72’s tileset on itch.io](https://0x72.itch.io/dungeontileset-ii), [blueapollo’s forest tileset](https://blueapollo.itch.io/16x16-forest-tileset), and forest foliage indexed by [OpenGameArt](https://opengameart.org/). The Kenney sheets gave the prototype one palette and a single open dedication.

## Switching art packs

Set a local atlas in **Settings**, or pass `--assets path/to/atlas.json` to the desktop commands. Use the bundled [atlas manifest](woodland/artwork/atlas.json) as the format. Each sprite reference is a sheet name and a zero-based row-major cell number. Manifests accept packed 16- or 32-pixel tiles and must define the named terrain groups and an idle sprite for every species. Additional `move`, `feed` and `attack` frame lists animate automatically. The default uses 32×32 source cells and scales sprites directly to the camera’s zoom. The census and inspector use the same idle artwork. Creature movement uses foot poses, directional facing and interpolated positions. Genetic markers and body-size bands use recorded variant and speed alleles.

Animals use dark-edged sprites, species-specific body sizes, and separate health and hunger bars. Animal health and vegetation vitality use the species palette. Regional ground colors distinguish meadow, wetland, bramble thicket, and deep canopy even through snow.
