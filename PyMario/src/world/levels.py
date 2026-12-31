"""ASCII level definitions for PyMario.

Legend:
    ``#`` ground            ``B`` brick              ``?`` coin question block
    ``M`` mushroom block    ``U`` used block         ``[ ] { }`` pipe pieces
    ``S`` player spawn      ``g`` Goomba              ``h`` Hopper
    ``o`` coin              ``F`` finish flagpole     space = empty cell
    ``~`` sand ground       ``C`` cactus hazard       ``P`` solid palm trunk
    ``L`` climbable vine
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

# Desert: sand floor with three jumpable pits, cacti as contact hazards,
# solid palm trunks, sandstone-styled pipes and block platforms.
LEVEL_4_ROWS: tuple[str, ...] = (
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                            ",
    "                                                                                         F  ",
    "           ooooo            ooo                       ooo                   oooo         F  ",
    "           ?BMB?        ooo ?BM                 ooo   ?BM             ooo   B?BM         F  ",
    "                                       oo                        ooo                     F  ",
    "                               P       []                  [] P                      P   F  ",
    "   S    C    g   C    h        P gC    {}  h C      g      {} P   hC       g     C   P h F  ",
    "~~~~~~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~",
    "~~~~~~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~   ~~~~~~~~~~~~~~~~~~~",
)

# Jungle: mossy floor with four pits, climbable vines reaching brick platforms,
# solid palm trunks and vines as an optional vertical route for bonus coins.
LEVEL_5_ROWS: tuple[str, ...] = (
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                    ",
    "                                                                                                F   ",
    "        ooooo     Lo          ooo                     ooo       Lo          ooo                 F   ",
    "        ?BMB?     Lo      ooo ?BM                 ooo ?BM       Lo      ooo ?BM             ooo F   ",
    "              BBBBLo                                        BBBBLo                              F   ",
    "                  L                 P   []                      L          P   []            P  F   ",
    "   S      g       L   h          g  P   {}  h             g     L   h      P   {}  g h       P  F   ",
    "##########################   #####################   ###################   #############   #########",
    "##########################   #####################   ###################   #############   #########",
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
    LevelDefinition(
        name="Scorching Dunes",
        theme="desert",
        time_limit=210,
        rows=LEVEL_4_ROWS,
    ),
    LevelDefinition(
        name="Emerald Canopy",
        theme="jungle",
        time_limit=220,
        rows=LEVEL_5_ROWS,
    ),
)


def get_level_count() -> int:
    """Return the total number of playable levels."""
    return len(LEVELS)
