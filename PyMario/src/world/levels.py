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


LEVEL_1_ROWS: tuple[str, ...] = (
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                        ",
    "                                                                                     F  ",
    "                                              oo                                     F  ",
    "         o  ?BMB?            o   oooo    ?B?         o    ?BM        ooo   o    ooo  F  ",
    "        o o                 o o  BBBB         []    o o              BBB  o o    ##  F  ",
    "                        []                    {}                                ###  F  ",
    "   S                g   {}            g       {}               g   h           ####  F  ",
    "############################   #####################   ###################   ###########",
    "############################   #####################   ###################   ###########",
)

LEVEL_2_ROWS: tuple[str, ...] = (
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                        ",
    "                                                                                                  F     ",
    "                                                                                           ooo    F     ",
    "                            ooo                         oo                      oo                F     ",
    "        ?B?            o     h    ?BM?      o              ooo  o    ?B?             o      ##    F     ",
    "     ooo              o o  BBBBB           o o          [] BBB o o              []  o o    ###    F     ",
    "                []                     []               {}                      {}        ####    F     ",
    "  S          g  {}                     {}       g   h   {}               g   h  {}       #####    F     ",
    "######################   ##################   #################   ##################   #################",
    "######################   ##################   #################   ##################   #################",
)

LEVEL_3_ROWS: tuple[str, ...] = (
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                                      ",
    "                                                                                                               F      ",
    "                                                                                                               F      ",
    "                                                                                                      ooo      F      ",
    "                       oo   oo                                         oo                                #     F      ",
    "        ?BMB?      o         h    o               o   ?BM ooo    o              o   B?B?   ooo  o       ##     F      ",
    "    ooo           o o  []  BBBB  o o             o o      BBB   o o    []      o o         BBB o o     ###     F      ",
    "                       {}                   []                         {}                             ####     F      ",
    "  S            g       {}              g  h {}       g        h        {}  g h          g h          #####  g  F      ",
    "##################   ############   #############   ############   ############   #############   ####################",
    "##################   ############   #############   ############   ############   #############   ####################",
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
