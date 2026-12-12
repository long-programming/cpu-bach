# Research and source notes

## The 1994 program

The primary evidence is the US disc identified in [the technical report](algorithm.md). Every address in that report is relative to the executable on that pressing. The factory menus were checked against the local image artwork, including the order of choices and the range of the weight indicators. Artwork, code and extracted settings stay on the owner's machine.

Sidney K. Meier and Jeffrey L. Briggs filed [US5496962A, System for real-time music composition and synthesis](https://patents.google.com/patent/US5496962A/en) on May 31, 1994. The description gives the design vocabulary. Large-scale form and thematic material guide smaller decisions. Constraints limit admissible alternatives and weighted preferences help evaluate them. Melody, rhythm, harmony and the relation between sounding voices all matter. A patent can describe many implementations. The arithmetic, offsets, samples and branch behavior in our report come from the executable.

The [Hardcore Gaming 101 retrospective](https://www.hardcoregaming101.net/sid-meiers-c-p-u-bach-3do-1994/) is useful for the listener's experience. [Planet Emulation's 3DO overview](https://www.planetemu.net/en/machine/3do) and [Libretro's Opera guide](https://docs.libretro.com/library/opera/) give platform context. The [3dt filesystem notes](https://github.com/trapexit/3dt/blob/master/docs/filesystem.md) help interpret the disc layout. Our isolated ARM tests require neither a BIOS nor a console emulator installation.

## A family of musical games

The shared problem is how to get variety while keeping neighboring events compatible. In these eighteenth-century games, the author has already written alternatives for a particular position. In C.P.U. Bach the executable also tries pitches, scores them against other voices and revisits decisions.

The [Musikalisches Würfelspiel (musical dice game)](https://en.wikipedia.org/wiki/Musikalisches_W%C3%BCrfelspiel) belongs to a wider tradition of combinatorial composition. Roger Moseley discusses musical play and recombination in [Keys to Play, chapter 3, especially pp. 167–171](https://tile.loc.gov/storage-services/master/gdc/gdcebookspublic/20/16/01/57/14/2016015714/2016015714.pdf#page=184). See also [E. Eugene Helm’s translation of Bach’s Einfall](https://www.jstor.org/stable/843301), [Kirnberger's Minuet and Trio](https://opus-infinity.org/dice_games/kirnberger_menuet_trio/info/) and [CMU's account of musical dice games and the Mozart attribution](https://www.cs.cmu.edu/~15322/book/ch14/00.html). We label the waltz “attributed to Mozart” because authorship is uncertain. There is no assumption that the game designers used these particular tables.

Partita plays modern transcriptions of historical material. Dynamics, tempi, instrument selection and random seeds are ours. The seeded interface offers 65,536 starting values, only a subset of the possible roll sequences. Repeats reuse the initial choices.

| Selection | How the selection works | Source and terms |
| --- | --- | --- |
| C. P. E. Bach, Einfall, 1757 | Six bars in C. Select one of nine rows independently for each hand, except that bar six uses a fixed bass row. Eleven choices give 9¹¹ theoretical roll sequences. Repeat the six bars. | [Justine Leon A. Uro's mdgBookSVG2Kit, pinned revision](https://github.com/justineuro/mdgBookSVG2Kit/tree/32fed55013026bae27715330d622ca184057ce1a), `mdg22mid+svg.sh`, [CC0](../partita/data/CC0.txt). |
| J. P. Kirnberger, Minuet and Trio, 1757 | Two separately playable dances in D and F. One uniform die selects a complete texture at each of 16 positions. Play AABB. Each dance has 96 source bars. | [Uro's mdgBookSVG3Kit, pinned revision](https://github.com/justineuro/mdgBookSVG3Kit/tree/b4a06ceaebcfe398e66d85ff1f38370cac1ac6c7), `mdg32mid+svg.sh`, [CC0](../partita/data/CC0.txt). |
| Dice waltz, attributed to Mozart, 1790s | Two dice select a row at each position. Seven is six times as likely as two. The first eight bars repeat with an alternate eighth bar, then the last eight play once. 176 numbered fragments plus 11 alternate endings. | [Aswin van Woudenberg's musical-dice-game, pinned revision](https://github.com/afvanwoudenberg/musical-dice-game/tree/2d50fcb60c1f4bbbbf1f39163afc41c47cfa8820), MusicXML and notebook index, [MIT notice](../partita/data/Waltz-MIT.txt). |

[convert.py](convert.py) reads the two ABC datasets as text, reads compressed MusicXML and parses a literal table from the notebook. Run `python3 -m research.convert /path/to/mdgBookSVG2Kit /path/to/mdgBookSVG3Kit /path/to/musical-dice-game` from the project root to regenerate the four JSON files. Their compact records store onset, duration and MIDI pitch at 24 pulses per quarter note. This conversion preserves the underlying note choices and drops engraving details such as slurs, grace notes and trill marks. The source projects' scripts and notebook are not executed.

## Licensing and attribution

The original project code and documentation are available under the [MIT License](../LICENSE). The historical musical-game transcriptions retain their separate CC0 and MIT terms and attribution. This project's license does not grant rights to the original C.P.U. Bach program, disc contents, third-party dependencies, or musical output generated by the original routines (including the example MIDI and recording). Those examples are provided for research and demonstration; no separate redistribution permission is asserted.

## Other approaches worth comparing

[DeepBach](https://arxiv.org/abs/1612.01010) learns conditional distributions for polyphonic writing and lets a user constrain notes. [BacHMMachine](https://arxiv.org/abs/2109.07623) models four-part harmonization with hidden Markov models. Both provide interesting comparisons for a future chorale evaluation. Neither is a dependency of this project. A useful comparison would hold a soprano line fixed and count crossings, cadence types, repeated notes and the range of each lower part.
