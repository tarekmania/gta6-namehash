# Name sources

The dictionary is built only from **public GTA V name lists**. No game
files, assets, or keys from GTA 6 are used, read, or redistributed — only
strings that were already public, hashed with joaat.

Default sources (metadata-gold), as built:

| Source | What it gives | Commit used |
|---|---|---|
| [dexyfex/CodeWalker](https://github.com/dexyfex/CodeWalker) | GTA V type and field names | `485d56b` |
| [DurtyFree/gta-v-data-dumps](https://github.com/DurtyFree/gta-v-data-dumps) | extracted game object names | `b65684e` |
| [alloc8or/gta5-nativedb-data](https://github.com/alloc8or/gta5-nativedb-data) | native function names | `424fb51` |

## Adding more corpora

`build` takes any number of directories or files, so you can widen coverage,
for example with [OpenIV-Team/RAGE-StringsDatabase](https://github.com/OpenIV-Team/RAGE-StringsDatabase)
(a large RAGE-wide string corpus):

```
python3 namehash.py build \
    path/to/CodeWalker path/to/gta-v-data-dumps path/to/gta5-nativedb-data \
    path/to/RAGE-StringsDatabase \
    -o dictionary.json
```

RDR2 lists ([femga/rdr3_discoveries](https://github.com/femga/rdr3_discoveries),
[alloc8or/rdr3-nativedb-data](https://github.com/alloc8or/rdr3-nativedb-data))
were checked against the unnamed hashes in the format notes on 2026-11-24 and
named none the GTA V lists do not, so they are not in the default build.

[OpenIV-Team/RAGE-StringsDatabase](https://github.com/OpenIV-Team/RAGE-StringsDatabase)
(commit `cebe8efa`, RDR2 archive items, audio tracks and text keys; 1.19 M
names, 2.2 M hashes, a 61 MB dictionary on its own) was checked on 2026-11-24
against the 1,322 hashes the format notes still leave unnamed. It matched 4,
about what chance gives at that size (0.7 expected): three are `x…` hash
literals, and `d9ec330c` = `standard_alpha_inst` (§12 calls it an emissive
"bulbs" shader family; a weak lead, not a name). Not in the default build.

Extra sources only add names; a wrong name never resolves a real hash by
chance (a 32-bit joaat collision is about 1 in 4 billion), so widening the
corpus is safe.

## Confirmed layer

`confirmed.json` is built from GTA 6 reverse-engineering repos that assign names
to real hashes:

- [TrinitronClient/GTA6-Asset-Info](https://github.com/TrinitronClient/GTA6-Asset-Info) — format notes
- [holdmysocks/SixNG](https://github.com/holdmysocks/SixNG) — asset extractor and its name tables

Re-run `build-confirmed` against these (and any new ones) to refresh it.

## Exe layer

`exe.json` is built from
[holdmysocks/SixNG](https://github.com/holdmysocks/SixNG)'s
`crates/sixng-core/src/names_exe.txt` (commit `078fb7a`, file dated
2026-11-26 in its header): 4,129 field, struct and enum names whose
case-sensitive `joaat` SixNG found in the executable's parser table. The names
themselves come from public GTA V meta names and one- and two-word
combinations of them, not from game strings; only the hashes they were checked
against come from the game. SixNG expects about 1 % chance matches, so the
layer is a tier of its own and never merged into `confirmed.json`.

Against the other layers on 2026-12-17: 767 are already confirmed (no
disagreement), 1,054 more were candidates (6 differ only in case, e.g.
`awards` where the GTA V list has `Awards`), and 2,308 were named by nothing.

## Name guesser runs

2026-12-10, against the 121 hashes the format notes leave unnamed (copy of
2026-11-22 in tarekmania/GTA6-Asset-Info; the Geeknasty mirror could not be
cloned that day), each with a random-hash control of 10× the targets:

| Run | Names tried | Target hits | Control rate per 121 |
|---|---|---|---|
| 300 words, depth 2, all prefixes and styles | 1.8 M | 0 | 0.0 (0.1 expected) |
| 2,000 words, depth 2 | 80 M | 4 | 1.2 (2.3 expected) |
| 120 words, depth 3, no upper case | 27 M | 1 | 0.5 (0.8 expected) |

Every hit is at or below the chance rate, so none is added. The one hit that
fits its context, `e59aa857` = `CVehicleTypeData` (§11 calls the block
«model info»), stays a lead to check against the data, not a name. The
unnamed note hashes are mostly per-asset values (morph targets, locale
groups), which word combinations do not reach.

## Collision surface ids: not guessed

A collision surface id is not a joaat. SixNG found it to be
`18 + elf(material name) % 32749` (`gamenames.rs`, e.g. `ROAD_TARMAC` =
`1c31`), so an id carries 15 bits, not 32. Against the 140 ids the notes left
unnamed, every 1,000 names tried give about 4 chance hits, and the
296,960 names of this dictionary give about 1,270. A hit says nothing there, whatever the
control run shows, so the guesser has no mode for these ids. SixNG names them
from the material lists it reads itself and adds only names that fit a known
family (`TERRAIN_…`); use its `surface_names.json`.
