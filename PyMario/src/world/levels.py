"""ASCII level definitions for PyMario.

Legend:
    ``#`` ground            ``B`` brick              ``?`` coin question block
    ``M`` mushroom block    ``U`` used block         ``[ ] { }`` pipe pieces
    ``S`` player spawn      ``g`` Goomba              ``h`` Hopper
    ``o`` coin              ``F`` finish flagpole     space = empty cell
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class LevelDefinition:
    """Immutable description of a single level."""

    name: str
    theme: str
    time_limit: int
    rows: tuple[str, ...]


# Every pipe / elevated block platform is followed by at least seven tiles of
# flat ground before the next pit, so a full-speed jump off a platform can
# never carry the player straight into a gap.
LEVEL_1_ROWS: tuple[str, ...] = (
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                     F  ",
    "                                              oo                            ooo      F  ",
    "         o  ?BMB?   o              o   oooo  ?B?               o         o  ?BM      F  ",
    "        o o                       o o  BBBB         []    o   o o       o o        # F  ",
    "                        []                          {}                            ## F  ",
    "   S                g   {}                       g  {}              h            ### F  ",
    "##################################   #########################   #######   #############",
    "##################################   #########################   #######   #############",
)

LEVEL_2_ROWS: tuple[str, ...] = (
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                    F   ",
    "                                      ooo                                                      ooo  F   ",
    "        ?B?              ooo   o o o  ?BM             o           o      o           o    o     #   F   ",
    "     ooo                       BBBBB                 o o    []          o o o o []  o o  o o   ##   F   ",
    "                []                          []              {}                  {}            ###   F   ",
    "  S          g  {}                          {}    g         {}   g   h          {}           ####   F   ",
    "#########################   #########################   ################   ##############   ############",
    "#########################   #########################   ################   ##############   ############",
)

LEVEL_3_ROWS: tuple[str, ...] = (
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                               F      ",
    "                                                   ooo                                                 ooo     F      ",
    "        ?BMB?         oooo        o      o   oooo  ?BM             o                 o     o    B?B     #      F      ",
    "    ooo                      []  o o    o o  BBBB                 o o    []         o o   o o          ##      F      ",
    "                             {}                         []               {}                           ###      F      ",
    "  S            g             {}   g                     {}  g  h         {}    g h                   ####    g F      ",
    "######################   ###############   #######################   ###############   #####   #######################",
    "######################   ###############   #######################   ###############   #####   #######################",
)


LEVELS: tuple[LevelDefinition, ...] = (
    LevelDefinition(
        name="Green Hills",
        theme="day",
        time_limit=220,
        rows=LEVEL_1_ROWS,
    ),
    LevelDefinition(
        name="Sunset Pipes",
        theme="sunset",
        time_limit=200,
        rows=LEVEL_2_ROWS,
    ),
    LevelDefinition(
        name="Midnight Citadel",
        theme="night",
        time_limit=200,
        rows=LEVEL_3_ROWS,
    ),
)


def get_level_count() -> int:
    """Return the total number of playable levels."""
    return len(LEVELS)
