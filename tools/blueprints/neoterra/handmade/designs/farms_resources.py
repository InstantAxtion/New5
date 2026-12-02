"""
Farmworks resource farms (decorations/resourcefarms/): small stone-and-spruce work sheds around proven vanilla
(Java 1.21.1) block-forming mechanics. None of these can deliver items into a chest on their own (cobblestone, stone,
basalt, ice, clay and concrete must be mined by a player; lava ends up in cauldrons; snow layers only drop snowballs
when a player breaks them with a shovel), so every farm_test has expect={} and instead plays the player: it mines the
generator cells (mine=, they must regenerate), presses the mud dispensers' buttons (presses=) and checks end-state
blocks (blocks=: lava cauldrons, clay, snow under the golems, water columns that stay where they should).

Fluid tricks used (checked against the 1.21.1 FlowingFluid / LiquidBlock code):
  * "water over a hole": a NON-source water block that has water (or air) below it never spreads sideways
    (FlowingFluid.spread -> isWaterHole). A lone water SOURCE whose four sides are solid feeds such a column forever.
    This keeps water next to a generator / concrete cell without ever flowing into it.
  * flowing lava touching water (side or above) -> cobblestone; lava flowing DOWN into water -> stone;
    flowing lava above soul soil touching blue ice -> basalt (LiquidBlock.shouldSpreadLiquid / LavaFluid.spreadTo).
  * lava fire safety: lava only lights fires through AIR cells above it, so every lava block has solid blocks over
    its whole 3x3 above-layer, and nothing flammable next to it.
Only water / lava SOURCE blocks are placed; cells marked "flow" are left as air and fill with flowing water in game.
"""
from hm import Design, design, AIR

SB = "stone_bricks"
CB = "cobblestone"
LOG = "stripped_spruce_log"
GLASS = "glass"
WATER = "water[level=0]"
LAVA = "lava[level=0]"


def logb(axis="y"):
    return f"{LOG}[axis={axis}]"


def slab(b, t="bottom"):
    return f"{b}_slab[type={t},waterlogged=false]"


def stair(b, facing, half="bottom"):
    return f"{b}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"


def lantern(d, x, y, z, hanging=True, soul=False):
    d.set(x, y, z, f"{'soul_lantern' if soul else 'lantern'}[hanging={'true' if hanging else 'false'},waterlogged=false]")


def chest(facing="north"):
    return f"chest[facing={facing},type=single,waterlogged=false]"


GEN_CELLS = [(g, 3, 8) for a in (3, 7, 11) for g in (a, a + 2)]      # the six generator cells (gens)
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


# ------------------------------------------------------------------------------------------------- the work shed
def shed(d, X1, Z1, X2, Z2, top, door_x, floor="smooth_stone", back_posts=True, windows_front=(), windows_side=(),
         roof=True):
    """Stone-brick plinth (y=2), cobble walls up to `top` with stripped-spruce corner posts / mid posts and a log
    beam on top, gable roof (ridge along x) with spruce-plank gable ends, door in the north wall."""
    gy = 1
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            d.set(x, gy, z, SB if x in (X1, X2) or z in (Z1, Z2) else floor)
    for y in range(gy + 1, top + 1):
        for x in range(X1, X2 + 1):
            for z in range(Z1, Z2 + 1):
                if x in (X1, X2) or z in (Z1, Z2):
                    d.set(x, y, z, SB if y == gy + 1 else CB)
                else:
                    d.set(x, y, z, AIR)
    posts = {(X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2)}
    for x in range(X1 + 4, X2 - 1, 4):
        posts.add((x, Z1))
        if back_posts:
            posts.add((x, Z2))
    for z in range(Z1 + 4, Z2 - 1, 4):
        posts.add((X1, z))
        posts.add((X2, z))
    for x in range(X1, X2 + 1):
        for z in (Z1, Z2):
            d.set(x, top, z, logb("x"))
    for z in range(Z1, Z2 + 1):
        for x in (X1, X2):
            d.set(x, top, z, logb("z"))
    for (x, z) in posts:
        for y in range(gy + 1, top + 1):
            d.set(x, y, z, logb("y"))
    for (x, z) in windows_front:
        d.set(x, 3, z, "glass_pane")
        d.set(x, 4, z, "glass_pane")
    for (x, z) in windows_side:
        d.set(x, 3, z, "glass_pane")
        d.set(x, 4, z, "glass_pane")
    d.door(door_x, gy + 1, Z1, "south", "spruce")
    if roof:
        d.gable(X1, Z1, X2, Z2, top + 1, axis="x", end="spruce_planks")


def approach(d, cx, Z1, signs):
    """Controller on the north edge, gravel path to the door, lantern posts and the entrance guide board."""
    for z in range(0, Z1):
        for x in (cx - 1, cx, cx + 1):
            d.set(x, 1, z, "gravel")
    d.hut(cx, 1, 0)
    for x in (cx - 2, cx + 2):
        d.set(x, 2, Z1 - 1, FENCE)
        lantern(d, x, 3, Z1 - 1, hanging=False)
    board(d, cx, Z1, signs)


def board(d, cx, Z1, signs, y=4):
    """Entrance guide board: 3-5 wall signs on the outside of the north wall over the door (y4, above the lantern
    posts), read left to right = east -> west for a player on the path facing the wall."""
    n = len(signs)
    d.sign_board(cx + (2 if n >= 4 else 1), y, Z1 - 1, "north", "west", signs, wood="spruce")


def label(d, x, y, z, facing, lines):
    """Wall sign on the spot (solid block behind it, opposite `facing`)."""
    d.sign(x, y, z, facing, lines, "spruce")


def tie_beams(d, xs, z1, z2, y, lamps=True, soul=False):
    for x in xs:
        for z in range(z1, z2 + 1):
            d.set(x, y, z, logb("z"))
        if lamps:
            lantern(d, x, y - 1, (z1 + z2) // 2, soul=soul)


# ================================================================================================ cobblestone
@design("cobblegen")
def cobblegen(pack, rel, L):
    """Six-cell player cobblestone generator (the classic lava + water gen, fluids kept apart by the hole trick).

    Per pair of cells (x = a, a+1, a+2; cells G at y3 z8, the player stands in the niche at z7):
        z9  lava source behind each G           (a,3,9) (c,3,9)
        z8  G  F  G                             F = (b,3,8): falling water from the source S = (b,4,8)
                                                H = (b,2,8): 1-deep pit under F (fills with water)
    F has water below it, so it never spreads sideways into G. When the player mines G, lava flows in from behind
    and, touching the water in F, turns into cobblestone at once (LiquidBlock.shouldSpreadLiquid)."""
    d = Design(pack, rel, size=(17, 16, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 10, 5
    cx = 8
    shed(d, X1, Z1, X2, Z2, top, cx, back_posts=False,
         windows_front=[(4, Z1), (5, Z1), (11, Z1), (12, Z1)], windows_side=[(X1, 4), (X1, 6), (X2, 4), (X2, 6)])
    # generator block: solid stone-brick mass along the back wall, 4 high (its top layer keeps lava fire-safe)
    d.fill(2, 2, 7, 14, 5, 9, SB)
    for x in range(2, 15):
        d.set(x, 5, 7, "chiseled_stone_bricks" if x % 4 == 0 else "polished_andesite")
    for a in (3, 7, 11):
        b, c = a + 1, a + 2
        for g in (a, c):
            d.set(g, 3, 8, CB)                  # the generator cell (pre-filled with cobble)
            d.set(g, 3, 9, LAVA)                # lava source behind it
            d.clear(g, 2, 7, g, 3, 7)           # niche the player stands in
            d.set(g, 4, 7, stair("stone_brick", "south", "top"))
        d.set(b, 4, 8, WATER)                   # source, four solid sides
        d.clear(b, 2, 8, b, 3, 8)               # flow: falling water column + pit
        d.set(b, 3, 7, GLASS)                   # watch the water
        d.set(b, 5, 8, GLASS)
    # room: storage, lights, bench
    tie_beams(d, (5, 11), 3, 6, top)
    d.set(2, 2, 3, chest("east"))
    d.tag(2, 2, 3, "farm_output")
    d.set(2, 2, 4, chest("east"))
    d.set(14, 2, 3, "crafting_table")
    d.set(14, 2, 4, "stonecutter[facing=west]")
    d.set(2, 2, 6, "barrel[facing=up,open=false]")
    approach(d, cx, Z1, [["COBBLESTONE", "GENERATOR", "Player-run", "Makes: cobble"],
                         ["BRING:", "a pickaxe", "(Efficiency", "is best)"],
                         ["SETUP: none.", "Lava + water", "are built in.", "Check 3 windows"],
                         ["HOW: stand in", "a niche, mine", "the block - it", "grows back"],
                         ["OUTPUT:", "you mine it.", "Chests inside", "on the right"]])
    for b in (4, 8, 12):                       # over each water window, between the two niches of a pair
        label(d, b, 4, 6, "north", ["MINE HERE", "<- 2 blocks ->", "stand in niche", "regrows: 1.5 s"])
    label(d, 2, 3, 3, "east", ["STORAGE", "cobblestone", "goes in these", "chests"])
    d.guide_book(6, 2, 3, "east", "Cobblestone Generator", [
        "COBBLESTONE\nGENERATOR\n\nMakes: cobblestone, as fast as you can mine it.\n\n6 generator blocks in "
        "the back wall, one in each niche.\n\nPlayer-run: nothing is collected for you.",
        "BRING\n\nA pickaxe (Efficiency and Unbreaking help).\n\nNothing else: the lava and the water are part "
        "of the building.\n\nRate: a mined block grows back in 1.5 seconds.",
        "SETUP\n\n1. Let the colony builder finish the shed.\n2. Look through the 3 small windows in the back "
        "wall: each must show falling water.\n3. Done - stand in a niche and mine.",
        "HOW IT WORKS\n\nBehind each block sits lava, next to it falls water. Mine the block: the lava flows in, "
        "touches the water and turns into cobblestone. The water drops into a pit, so it never spills into your niche.",
        "TIPS\n\n- Never break the glass or the stone around the lava and water.\n- No cobble in one pair? Its "
        "window shows no water: the builder did not place it.\n- Stonecutter on the left of the door.",
    ])
    # the test mines every generator cell every 40 ticks; each must regenerate (lava 30 ticks)
    d.farm_test(expect={}, ticks=1200, mine=[(x, y, z, "minecraft:cobblestone", 10) for (x, y, z) in GEN_CELLS],
                blocks=[(b, 3, 8, "minecraft:water") for b in (4, 8, 12)] + [(g, 3, 7, "minecraft:air")
                        for a in (3, 7, 11) for g in (a, a + 2)])
    return d


# ================================================================================================ stone
@design("stonegen")
def stonegen(pack, rel, L):
    """Six-cell player stone generator (lava falling into water makes stone), plus a smooth-stone furnace bench.

    Per pair (x = a, a+1, a+2):
        y4  lava source above each G            (a,4,8) (c,4,8)
        y3  G  W  G                             W = (b,3,8) water source (sides solid except the two G cells)
        y2  H  #  H                             H = pit under each G
    Mining G: the water source flows into G at once (5 ticks); G has a hole under it, so that water only falls and
    never spreads further. The lava above (30 ticks) then flows down into the water -> stone (LavaFluid.spreadTo).
    The player looks through a 1-high window (g,3,7) over a sill and mines G from the corridor (z6)."""
    d = Design(pack, rel, size=(17, 16, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 10, 5
    cx = 8
    shed(d, X1, Z1, X2, Z2, top, cx, back_posts=False,
         windows_front=[(4, Z1), (5, Z1), (11, Z1), (12, Z1)], windows_side=[(X1, 4), (X2, 4), (X2, 6)])
    d.fill(2, 2, 7, 14, 5, 9, SB)
    for x in range(2, 15):
        d.set(x, 2, 7, "polished_andesite")
        d.set(x, 5, 7, "chiseled_stone_bricks" if x % 4 == 0 else "smooth_stone")
    for a in (3, 7, 11):
        b, c = a + 1, a + 2
        for g in (a, c):
            d.set(g, 3, 8, "stone")            # the generator cell (pre-filled with stone)
            d.set(g, 2, 8, AIR)                 # pit under it (flow)
            d.set(g, 4, 8, LAVA)                # lava source above it
            d.set(g, 3, 7, AIR)                 # window to mine through
        d.set(b, 3, 8, WATER)
        d.set(b, 3, 7, GLASS)
    tie_beams(d, (5, 11), 3, 6, top)
    # smooth-stone bench: two furnaces with fuel chests, by the west wall
    d.set(2, 2, 3, chest("east"))
    d.tag(2, 2, 3, "farm_output")
    d.set(2, 2, 4, "furnace[facing=east,lit=false]")
    d.set(2, 2, 5, "furnace[facing=east,lit=false]")
    d.set(14, 2, 3, chest("west"))
    d.set(14, 2, 4, "crafting_table")
    d.set(14, 2, 5, "stonecutter[facing=west]")
    approach(d, cx, Z1, [["STONE", "GENERATOR", "Player-run", "Makes: stone"],
                         ["BRING: a Silk", "Touch pickaxe", "(without it you", "get cobble)"],
                         ["OPTIONAL: coal", "for the 2", "furnaces:", "smooth stone"],
                         ["HOW: mine the", "stone through", "a window in", "the back wall"],
                         ["OUTPUT:", "you mine it.", "Chests and", "furnaces inside"]])
    for b in (4, 8, 12):
        label(d, b, 4, 6, "north", ["MINE HERE", "<- 2 windows ->", "regrows in", "about 2 s"])
    label(d, 2, 3, 3, "east", ["STORAGE", "stone goes in", "this chest"])
    label(d, 2, 3, 5, "east", ["FURNACES", "stone -> smooth", "stone", "FUEL: coal"])
    label(d, 14, 3, 3, "west", ["STORAGE", "spare chest"])
    d.guide_book(6, 2, 3, "east", "Stone Generator", [
        "STONE GENERATOR\n\nMakes: stone (not cobble), as fast as you can mine it.\n\n6 generator blocks "
        "behind small windows in the back wall.\n\nPlayer-run: nothing is collected for you.",
        "BRING\n\nA Silk Touch pickaxe: without it stone drops cobblestone.\n\nFor smooth stone: coal or other "
        "fuel for the 2 furnaces by the door.\n\nRate: a block grows back in about 2 s.",
        "SETUP\n\n1. Let the colony builder finish (it places the lava and water).\n2. Each window must show a "
        "stone block; the water between a pair sits behind glass.\n3. Mine through the windows.",
        "HOW IT WORKS\n\nAbove each block is lava, beside it a water source. Mine the block: water runs into the "
        "gap and down a pit, then the lava flows down onto the water and turns into stone.",
        "TIPS\n\n- Never break the glass or the blocks around the lava.\n- Mine only the block in the window, "
        "not the floor under it.\n- Smooth stone: stone + fuel in a furnace.",
    ])
    d.farm_test(expect={}, ticks=1200, mine=[(x, y, z, "minecraft:stone", 10) for (x, y, z) in GEN_CELLS],
                blocks=[(g, 3, 7, "minecraft:air") for a in (3, 7, 11) for g in (a, a + 2)]
                + [(b, 3, 8, "minecraft:water") for b in (4, 8, 12)])
    return d


# ================================================================================================ basalt
@design("basaltgen")
def basaltgen(pack, rel, L):
    """Six-cell player basalt generator: lava flowing over soul soil next to blue ice turns into basalt.

    Per pair (x = a, a+1, a+2):  z9 lava source behind each G;  z8  G  BI  G  (blue ice between);  soul soil under
    each G. No water anywhere. The lava sources stand on stone bricks (a source on soul soil next to blue ice would
    itself turn to basalt)."""
    d = Design(pack, rel, size=(17, 16, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 10, 5
    cx = 8
    shed(d, X1, Z1, X2, Z2, top, cx, back_posts=False,
         windows_front=[(4, Z1), (5, Z1), (11, Z1), (12, Z1)], windows_side=[(X1, 4), (X1, 6), (X2, 4), (X2, 6)])
    d.fill(2, 2, 7, 14, 5, 9, SB)
    for x in range(2, 15):
        d.set(x, 5, 7, "polished_basalt[axis=x]")
    for a in (3, 7, 11):
        b, c = a + 1, a + 2
        for g in (a, c):
            d.set(g, 2, 8, "soul_soil")
            d.set(g, 3, 8, "basalt[axis=y]")    # the generator cell (pre-filled)
            d.set(g, 3, 9, LAVA)
            d.clear(g, 2, 7, g, 3, 7)
            d.set(g, 4, 7, stair("stone_brick", "south", "top"))
        d.set(b, 3, 8, "blue_ice")
        d.set(b, 3, 7, GLASS)
        d.set(b, 2, 7, "polished_basalt[axis=y]")
        d.set(b, 4, 7, "polished_basalt[axis=y]")
    tie_beams(d, (5, 11), 3, 6, top)
    d.set(2, 2, 3, chest("east"))
    d.tag(2, 2, 3, "farm_output")
    d.set(2, 2, 4, chest("east"))
    d.set(14, 2, 3, "stonecutter[facing=west]")
    d.set(14, 2, 4, "crafting_table")
    approach(d, cx, Z1, [["BASALT", "GENERATOR", "Player-run", "Makes: basalt"],
                         ["BRING:", "a pickaxe", "Works in any", "dimension"],
                         ["HOW: stand in", "a niche, mine", "the block - it", "grows back"],
                         ["OUTPUT:", "you mine it.", "Chests inside", "on the right"]])
    for b in (4, 8, 12):
        label(d, b, 4, 6, "north", ["MINE HERE", "<- 2 blocks ->", "stand in niche", "regrows: 1.5 s"])
    label(d, 2, 3, 3, "east", ["STORAGE", "basalt goes in", "these chests"])
    d.guide_book(6, 2, 3, "east", "Basalt Generator", [
        "BASALT GENERATOR\n\nMakes: basalt, as fast as you can mine it.\n\n6 generator blocks, one in each "
        "niche of the back wall.\n\nPlayer-run: nothing is collected for you.",
        "BRING\n\nA pickaxe. Nothing else: the lava, soul soil and blue ice are part of the building.\n\n"
        "Rate: a block grows back in about 1.5 s.\n\nWorks in the Overworld too.",
        "SETUP\n\n1. Let the colony builder finish (it places the lava).\n2. Every niche must show a basalt "
        "block, with blue ice between the two of a pair.\n3. Stand in a niche and mine.",
        "HOW IT WORKS\n\nLava sits behind each block, soul soil under it and blue ice beside it. Lava that flows "
        "over soul soil next to blue ice turns into basalt.",
        "TIPS\n\n- Never mine the soul soil under the block or the blue ice: then it stops.\n- Never break the "
        "walls around the lava.\n- Polished basalt: use the stonecutter.",
    ])
    d.farm_test(expect={}, ticks=1200, mine=[(x, y, z, "minecraft:basalt", 10) for (x, y, z) in GEN_CELLS])
    return d


# ================================================================================================ lava
@design("lavafarm")
def lavafarm(pack, rel, L):
    """Lava dripstone farm: 10 lava source cells sit in a sealed tank layer (y7) above the ceiling; a pointed
    dripstone hangs under the ceiling block below each (y5) and drips into a cauldron on the floor (y2), filling it
    with lava (about one fill per ~20 min per cauldron at the normal random-tick speed). Glass skylights over the
    lava, flat stone roof (no timber near the lava). Bring buckets."""
    d = Design(pack, rel, size=(15, 12, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 13, 10, 7
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, roof=False,
         windows_front=[(3, Z1), (4, Z1), (10, Z1), (11, Z1)],
         windows_side=[(X1, 4), (X1, 6), (X1, 8), (X2, 4), (X2, 6), (X2, 8)])
    spots = [(x, z) for z in (4, 8) for x in (3, 5, 7, 9, 11)]
    d.fill(2, 6, 3, 12, 6, 9, SB)                         # ceiling
    d.fill(2, 7, 3, 12, 7, 9, SB)                         # tank layer
    for (x, z) in spots:
        d.set(x, 7, z, LAVA)
        d.set(x, 5, z, "pointed_dripstone[thickness=tip,vertical_direction=down,waterlogged=false]")
        d.set(x, 2, z, "cauldron")
    # roof deck over everything (solid over every lava cell), glass skylights, parapet with coping
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            edge = x in (X1, X2) or z in (Z1, Z2)
            d.set(x, 8, z, SB if edge else slab("stone_brick", "top"))
            if edge:
                d.set(x, 9, z, slab("stone_brick"))
    for (x, z) in spots:
        d.set(x, 8, z, GLASS)
    for (x, z) in ((X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2)):
        d.set(x, 9, z, SB)
        lantern(d, x, 10, z, hanging=False)
    # lights under the ceiling over the aisle, tool corner
    for x in (4, 10):
        lantern(d, x, 5, 6)
    d.set(12, 2, 6, chest("west"))
    d.tag(12, 2, 6, "farm_output")
    d.set(2, 2, 6, "barrel[facing=up,open=false]")
    approach(d, cx, Z1, [["LAVA FARM", "Dripstone", "Makes: lava", "in cauldrons"],
                         ["BRING:", "empty buckets", "Nothing else:", "lava built in"],
                         ["HOW: lava drips", "from the roof", "into the 10", "cauldrons"],
                         ["SLOW: about", "20 min each.", "Stay nearby", "(chunk loaded)"],
                         ["OUTPUT:", "full cauldrons", "inside: scoop", "with a bucket"]])
    label(d, 5, 3, 3, "south", ["CAULDRONS", "Full = lava.", "Right-click", "with a bucket"])
    label(d, 12, 3, 5, "west", ["STORAGE ->", "buckets and", "tools"])
    d.guide_book(10, 2, 3, "west", "Lava Farm", [
        "LAVA DRIPSTONE FARM\n\nMakes: lava. 10 cauldrons slowly fill with lava dripping from pointed "
        "dripstone.\n\nRate: about one full cauldron every 20 minutes each, so ~1 bucket every 2 minutes in all.",
        "BRING\n\nEmpty buckets. That's all: the lava sources sit sealed above the ceiling and are never used "
        "up.\n\nGood fuel: 1 lava bucket smelts 100 items.",
        "SETUP\n\n1. Let the colony builder finish (it places the lava over the ceiling).\n2. Check: a dripstone "
        "tip hangs over every cauldron.\n3. Wait, then scoop the full cauldrons.",
        "HOW IT WORKS\n\nA pointed dripstone hanging under a block with lava on top drips lava now and then. "
        "The cauldron under the tip catches it and is full at once.",
        "TIPS\n\n- It only works while you are nearby (the chunk must be loaded).\n- Never break the ceiling or "
        "the dripstone.\n- An emptied cauldron fills again.",
    ])
    # output is lava in cauldrons (blocks, collected by bucket): ~2300 ticks per cauldron at x10 random ticks
    d.farm_test(expect={}, ticks=12000, blocks=[(x, 2, z, "minecraft:lava_cauldron") for (x, z) in spots],
                blocks_min=7)
    return d


# ================================================================================================ snow
@design("snowfarm")
def snowfarm(pack, rel, L):
    """Snow golem yard: a roofed 11x6 smooth-stone yard behind a glass partition; snow golems walking on it leave
    a layer of snow on every free cell they step on (SnowGolem.aiStep, any biome where golems do not melt).
    Snow layers only drop snowballs when a player breaks them with a shovel (loot table needs an entity, block needs
    the tool), so the harvest is manual: walk the yard with a shovel. Soul lanterns only (light 10): brighter than 0
    so no mobs spawn, but below 12 so the snow does not melt. The roof keeps rain off the golems."""
    d = Design(pack, rel, size=(15, 16, 15), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 13, 12, 5
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (10, Z1), (11, Z1)],
         windows_side=[(X1, 7), (X1, 8), (X1, 10), (X2, 7), (X2, 8), (X2, 10)], floor="spruce_planks")
    for x in range(2, 13):
        for z in range(6, 12):
            d.set(x, 1, z, "smooth_stone")
    # glass partition (full height: golems cannot jump it) with a door into the yard
    for x in range(2, 13):
        d.set(x, 2, 5, SB)
        for y in range(3, top + 1):
            d.set(x, y, 5, "glass_pane")
    d.set(cx, 2, 5, AIR)
    d.door(cx, 2, 5, "south", "spruce")
    for x in (cx - 1, cx + 1):                 # log door posts (still a full-height wall) to hang the labels on
        for y in range(3, top + 1):
            d.set(x, y, 5, logb())
    tie_beams(d, (4, 10), 6, 11, top, soul=True)
    lantern(d, cx, 4, 3, soul=True)
    d.set(cx, top, 3, logb("x"))
    for x in range(2, 13):
        d.set(x, top, 3, logb("x"))
    # vestibule: tool rack corner, storage
    d.set(2, 2, 3, chest("east"))
    d.tag(2, 2, 3, "farm_output")
    d.set(2, 2, 4, chest("east"))
    d.set(12, 2, 3, "crafting_table")
    d.set(12, 2, 4, "barrel[facing=up,open=false]")
    d.set(12, 3, 4, "carved_pumpkin[facing=west]")
    approach(d, cx, Z1, [["SNOW GOLEM", "YARD", "Player-run", "Makes: snow"],
                         ["BRING: 2 snow", "golems. Build:", "2 snow blocks +", "carved pumpkin"],
                         ["1. Golems into", "the back yard", "2. Close door", "3. Bring shovel"],
                         ["Not in desert,", "savanna, bad-", "lands or Nether", "(golems melt)"],
                         ["OUTPUT: shovel", "the snow in the", "yard. Chests", "by the door"]])
    label(d, cx + 1, 3, 4, "north", ["GOLEMS IN HERE", "Build 2 golems", "in the yard,", "then close door"])
    label(d, cx - 1, 3, 4, "north", ["HARVEST:", "walk the yard", "with a shovel", "-> snowballs"])
    label(d, 2, 3, 3, "east", ["STORAGE", "snowballs and", "snow blocks"])
    d.guide_book(10, 2, 3, "west", "Snow Golem Yard", [
        "SNOW GOLEM YARD\n\nMakes: snow. Snow golems walking around the yard leave a thin layer of snow "
        "behind them.\n\nPlayer-run: you shovel the snow yourself (snowballs).",
        "BRING\n\n2 or more snow golems. To build one in the yard: 2 snow blocks stacked, a carved pumpkin on "
        "top.\n\nA shovel to harvest: each snow layer gives 1 snowball.",
        "SETUP\n\n1. Go through the glass door into the yard.\n2. Build the golems there (or lead them in on a "
        "lead).\n3. Close the door behind you.\n4. Come back later with a shovel.",
        "HOW IT WORKS\n\nA snow golem puts a snow layer on every free spot it steps on. The roof keeps the rain "
        "off them and the dim soul lanterns keep the light low, so the snow does not melt.",
        "TIPS\n\n- Golems melt in hot biomes: desert, savanna, badlands, Nether.\n- Needs the mobGriefing rule "
        "on (the default).\n- 4 snowballs = 1 snow block.",
    ])
    d.farm_test(expect={}, spawns=[("minecraft:snow_golem", 5, 2, 8, 1), ("minecraft:snow_golem", 9, 2, 9, 1)],
                ticks=1200, blocks=[(x, 2, z, "minecraft:snow") for (x, z) in ((5, 8), (9, 9), (4, 8), (6, 8),
                                                                                (8, 9), (10, 9))], blocks_min=2)
    return d


# ================================================================================================ ice
@design("icefarm")
def icefarm(pack, rel, L):
    """Ice pond: two 11x3 pools of water sources open to the sky, a walkway between them, low light (soul
    lanterns, block light < 10 at the water) so the pools freeze over in snowy biomes. Harvest the ice with a Silk
    Touch pickaxe (breaking ice without it turns it back into a water source that refreezes). In the well house:
    a 2x2 infinite water source under the roof (never freezes) to refill harvested pool cells by bucket."""
    d = Design(pack, rel, size=(17, 14, 21), gy=1, paving="grass_block")
    cx = 8
    # well house
    X1, Z1, X2, Z2, top = 4, 2, 12, 7, 5
    shed(d, X1, Z1, X2, Z2, top, cx, floor="spruce_planks", windows_front=[(5, Z1), (11, Z1)],
         windows_side=[(X1, 4), (X2, 4)])
    for x in (7, 8):
        for z in (4, 5):
            d.set(x, 0, z, SB)
            d.set(x, 1, z, WATER)          # 2x2 infinite source (sunk into the floor)
    for x in range(6, 10):
        for z in range(3, 7):
            if not (x in (7, 8) and z in (4, 5)):
                d.set(x, 1, z, SB)
    for (x, z) in ((6, 3), (9, 3), (6, 6), (9, 6)):
        d.set(x, 2, z, FENCE)
        d.set(x, 3, z, FENCE)
    d.fill(6, 4, 3, 9, 4, 6, slab("spruce"))
    d.clear(7, 4, 4, 8, 4, 5)
    lantern(d, 5, 4, 6, hanging=False, soul=True)
    d.set(5, 3, 6, slab("spruce", "top"))
    d.set(5, 2, 6, "barrel[facing=up,open=false]")
    d.set(11, 2, 3, chest("west"))
    d.tag(11, 2, 3, "farm_output")
    d.set(11, 2, 4, chest("west"))
    d.door(cx, 2, Z2, "north", "spruce")
    # pond yard behind the house
    YZ1, YZ2 = 8, 19
    for x in range(1, 16):
        for z in range(YZ1, YZ2 + 1):
            d.set(x, 1, z, "gravel")
    pools = [(z1, z1 + 2) for z1 in (10, 14)]
    for (z1, z2) in pools:
        for x in range(2, 15):
            for z in range(z1 - 1, z2 + 2):
                d.set(x, 1, z, SB)
        for x in range(3, 14):
            for z in range(z1, z2 + 1):
                d.set(x, 0, z, SB)
                d.set(x, 1, z, WATER)
    for x in range(2, 15):
        d.set(x, 1, 13, "spruce_planks")       # walkway between the pools
    # fence around the yard (fence posts with soul lanterns), gate-free: entry through the house
    for x in range(0, 17):
        d.set(x, 2, YZ2 + 1, FENCE)
    for z in range(YZ1, YZ2 + 2):
        d.set(0, 2, z, FENCE)
        d.set(16, 2, z, FENCE)
    for x in range(0, 17):
        if not (X1 <= x <= X2):
            d.set(x, 2, YZ1, FENCE)
    for (x, z) in ((0, YZ1), (16, YZ1), (0, YZ2 + 1), (16, YZ2 + 1), (0, 13), (16, 13), (8, YZ2 + 1)):
        d.set(x, 2, z, SB)
        lantern(d, x, 3, z, hanging=False, soul=True)
    for (x, z) in ((2, 13), (14, 13)):
        d.set(x, 2, z, FENCE)
        lantern(d, x, 3, z, hanging=False, soul=True)
    approach(d, cx, Z1, [["ICE POND", "Player-run", "Makes: ice"],
                         ["BRING: a Silk", "Touch pickaxe", "and a water", "bucket"],
                         ["SNOWY BIOMES", "ONLY: the", "ponds must", "freeze over"],
                         ["1. Wait: ponds", "freeze over", "2. Mine the ice", "(Silk Touch)"],
                         ["OUTPUT: ponds", "behind the", "house. Chests", "inside"]])
    label(d, 7, 3, 3, "south", ["WATER WELL", "never runs dry:", "refill pond", "holes here"])
    label(d, 11, 3, 3, "west", ["STORAGE", "ice and tools"])
    label(d, 9, 3, Z2 + 1, "south", ["ICE PONDS", "Mine ice with", "SILK TOUCH:", "else it melts"])
    label(d, 7, 3, Z2 + 1, "south", ["Hole in a pond?", "Fill it with a", "water bucket", "from the well"])
    d.guide_book(5, 2, 3, "south", "Ice Pond", [
        "ICE POND\n\nMakes: ice. Two ponds of water behind the house freeze over in cold weather.\n\n"
        "Player-run: you mine the ice yourself.\n\nRate: depends on the biome - the colder, the faster.",
        "BRING\n\nA Silk Touch pickaxe: ice mined without it turns back into water.\n\nA water bucket to "
        "refill holes.\n\nBuild it ONLY in a snowy biome (snowy plains, snowy taiga, ice spikes...).",
        "SETUP\n\n1. Let the colony builder finish: it places the water in both ponds and the well. Check "
        "the ponds are full.\n2. Wait for the frost.\n3. Mine the ice from the walkway between the ponds.",
        "HOW IT WORKS\n\nIn a cold biome still water open to the sky freezes into ice. The yard is lit only by "
        "dim soul lanterns, because bright light stops water from freezing.",
        "TIPS\n\n- No roof over the ponds and no torches next to them.\n- The well inside never freezes (it is "
        "under the roof): fill your bucket there.\n- 9 ice = 1 packed ice.",
    ])
    # the 2x2 well stays four sources (roofed: never freezes); pool cells stay water (or ice in snowy biomes)
    d.farm_test(expect={}, ticks=1200, blocks=[(x, 1, z, "minecraft:water") for x in (7, 8) for z in (4, 5)]
                + [(x, 1, z, "minecraft:water") for x in (3, 8, 13) for z in (10, 16)], blocks_min=4)
    return d


# ================================================================================================ mud & clay
@design("mudclay")
def mudclay(pack, rel, L):
    """Mud & clay works: five drying niches along the back wall. In each niche a dirt block sits on a stone-brick
    root block with a pointed dripstone hanging under it; a dispenser above faces down onto the dirt.
      1. load water bottles into the dispensers, press the button -> the dirt turns into mud (dispenser behaviour
         of water bottles on dirt) and the empty bottle stays in the dispenser;
      2. the dripstone drains the mud: it becomes clay after a few random ticks (PointedDripstoneBlock, no cauldron);
      3. mine the clay (4 clay balls, by hand), put a new dirt block in the niche, press again.
    A one-block water basin at the entrance refills glass bottles forever (bottling never uses up a source)."""
    d = Design(pack, rel, size=(15, 14, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 13, 10, 6
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, back_posts=False, windows_front=[(3, Z1), (4, Z1), (10, Z1), (11, Z1)],
         windows_side=[(X1, 4), (X1, 6), (X2, 4), (X2, 6)])
    d.fill(2, 2, 8, 12, top - 1, 9, SB)                   # back works wall
    for x in range(2, 13):
        d.set(x, top - 1, 8, "polished_andesite")
    for x in (3, 5, 7, 9, 11):
        d.set(x, 2, 8, "pointed_dripstone[thickness=tip,vertical_direction=down,waterlogged=false]")
        d.set(x, 3, 8, SB)                                 # root block
        d.set(x, 4, 8, "dirt")                             # becomes mud, then clay
        d.set(x, 5, 8, "dispenser[facing=down,triggered=false]")
        d.set(x, 5, 7, "stone_button[face=wall,facing=north,powered=false]")
        d.set(x, 1, 8, "mud_bricks")
    for x in (2, 4, 6, 8, 10, 12):
        d.set(x, 4, 8, "mud_bricks")
        d.set(x, 2, 8, "mud_bricks")
        d.set(x, 3, 8, "mud_bricks")
    # bottle basin (1x1 water source, solid all round) and storage
    d.set(3, 1, 3, SB)
    d.set(3, 2, 3, WATER)
    for (x, z) in ((2, 3), (4, 3), (3, 4)):
        d.set(x, 2, z, SB)
    d.set(4, 2, 4, SB)
    d.set(2, 2, 4, SB)
    d.set(12, 2, 3, chest("west"))
    d.tag(12, 2, 3, "farm_output")
    d.set(12, 2, 4, chest("west"))
    d.set(12, 2, 6, "barrel[facing=up,open=false]")
    tie_beams(d, (5, 9), 3, 6, top)
    approach(d, cx, Z1, [["MUD & CLAY", "WORKS", "Player-run", "Makes: clay"],
                         ["BRING: glass", "bottles (fill", "at the basin)", "and dirt"],
                         ["1. Water bottle", "into each", "dispenser", "2. Press button"],
                         ["3. Mud dries to", "clay (minutes)", "4. Mine clay,", "put new dirt"],
                         ["OUTPUT: clay", "in the 5 wall", "niches: mine it", "(4 clay balls)"]])
    # between the niches, on the mud-brick piers (the buttons stay free)
    label(d, 4, 4, 7, "north", ["INPUT above:", "water bottles", "in dispenser,", "press button"])
    label(d, 6, 4, 7, "north", ["<- NICHES ->", "dirt -> mud ->", "clay. Mine the", "clay by hand"])
    label(d, 8, 4, 7, "north", ["NEW ROUND:", "put a dirt", "block back in,", "press again"])
    label(d, 10, 4, 7, "north", ["Empty bottles", "stay in the", "dispenser:", "refill them"])
    label(d, 2, 3, 3, "east", ["WATER BASIN", "fill glass", "bottles here", "(never empties)"])
    label(d, 12, 3, 3, "west", ["STORAGE", "clay, dirt and", "bottles"])
    d.guide_book(10, 2, 3, "west", "Mud and Clay Works", [
        "MUD & CLAY WORKS\n\nMakes: clay blocks (4 clay balls each) from dirt and water, in 5 niches in the "
        "back wall.\n\nPlayer-run: you load, press and mine.\n\nRate: a niche dries in a few minutes.",
        "BRING\n\nGlass bottles: fill them at the water basin by the door (it never runs dry).\n\nDirt "
        "blocks: one per clay block (coarse or rooted dirt work too).",
        "SETUP\n\n1. Put water bottles into the 5 dispensers above the niches.\n2. Press each button: the dirt "
        "turns into mud.\n3. Wait until the mud has turned into clay.",
        "4. Mine the clay (by hand or with a shovel).\n5. Place a new dirt block in the empty niche.\n6. Press "
        "the button again.\n\nThe empty bottle stays in the dispenser: take it out and refill it at the basin.",
        "HOW IT WORKS\n\nA water bottle splashed on dirt makes mud. The mud sits on a block with a pointed "
        "dripstone under it: the dripstone drains the mud and it dries into clay.",
        "TIPS\n\n- Never break the dripstone tips under the niches.\n- It only dries while you are nearby "
        "(chunk loaded).\n- Clay balls: smelt into bricks.",
    ])
    # the test presses the buttons (dirt -> mud), the dripstone then dries the mud into clay
    d.farm_test(expect={}, ticks=4000, inputs={(x, 5, 8): [("minecraft:potion", 1)] for x in (3, 5, 7, 9, 11)},
                presses=[(x, 5, 7) for x in (3, 5, 7, 9, 11)],
                blocks=[(x, 4, 8, "minecraft:clay") for x in (3, 5, 7, 9, 11)], blocks_min=4)
    return d


# ================================================================================================ concrete
@design("concretestation")
def concretestation(pack, rel, L):
    """Concrete station: two fountain kiosks. Each has a water source S (y5) inside a solid stone cap, falling as a
    column through y4/y3 into a 1-deep pit (y2). Four pedestals around the pit: concrete powder placed on a pedestal
    (y3) touches the falling water and hardens at once (ConcretePowderBlock). The column has water below it, so it
    never spreads sideways - the pedestal cells stay dry when the concrete is mined away."""
    d = Design(pack, rel, size=(15, 14, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 13, 10, 6
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (10, Z1), (11, Z1)],
         windows_side=[(X1, 4), (X1, 6), (X1, 8), (X2, 4), (X2, 6), (X2, 8)])
    samples = {4: ("white_concrete", "light_blue_concrete"), 10: ("orange_concrete", "lime_concrete")}
    for fx in (4, 10):
        fz = 6
        d.set(fx, 2, fz, AIR)                              # pit (flow)
        for (x, z) in ((fx - 1, fz), (fx + 1, fz), (fx, fz - 1), (fx, fz + 1)):
            d.set(x, 2, z, "polished_andesite")            # pedestals
        for (x, z) in ((fx - 1, fz - 1), (fx + 1, fz - 1), (fx - 1, fz + 1), (fx + 1, fz + 1)):
            for y in (2, 3, 4):
                d.set(x, y, z, logb("y"))
        for x in range(fx - 1, fx + 2):
            for z in range(fz - 1, fz + 2):
                d.set(x, 5, z, SB)
        d.set(fx, 5, fz, WATER)                            # source; the column below is flow
        d.set(fx, 6, fz, slab("stone_brick"))
        for (x, z) in ((fx - 1, fz), (fx + 1, fz), (fx, fz - 1), (fx, fz + 1)):
            d.set(x, 6, z, stair("stone_brick", {(-1, 0): "east", (1, 0): "west", (0, -1): "south",
                                                 (0, 1): "north"}[(x - fx, z - fz)]))
        a, b = samples[fx]
        d.set(fx - 1, 3, fz, a)
        d.set(fx + 1, 3, fz, b)
    # storage: powder in, concrete out
    d.set(2, 2, 3, chest("east"))
    d.set(2, 2, 4, chest("east"))
    d.set(12, 2, 3, chest("west"))
    d.tag(12, 2, 3, "farm_output")
    d.set(12, 2, 4, chest("west"))
    d.set(2, 2, 9, "barrel[facing=up,open=false]")
    d.set(12, 2, 9, "barrel[facing=up,open=false]")
    d.set(7, 2, 9, "crafting_table")
    tie_beams(d, (7,), 3, 9, top)
    lantern(d, 7, top - 1, 3)
    approach(d, cx, Z1, [["CONCRETE", "STATION", "Player-run", "Makes: concrete"],
                         ["BRING:", "concrete powder", "(any colour)", "and a pickaxe"],
                         ["1. Place powder", "on a pedestal", "by the water", "-> concrete"],
                         ["2. Mine it", "3. Place the", "next powder.", "Repeat!"],
                         ["OUTPUT:", "you mine it.", "Chests on both", "sides inside"]])
    for fx in (4, 10):                         # on the kiosk's front corner posts
        label(d, fx - 1, 3, 4, "north", ["PEDESTALS", "Put powder on", "the 4 stones", "by the water"])
        label(d, fx + 1, 3, 4, "north", ["It hardens at", "once. Mine it", "with a pickaxe", "and go again"])
    label(d, 2, 3, 3, "east", ["POWDER", "keep your", "powder here"])
    label(d, 12, 3, 3, "west", ["OUTPUT", "keep finished", "concrete here"])
    d.guide_book(9, 2, 3, "west", "Concrete Station", [
        "CONCRETE STATION\n\nMakes: concrete of any colour from concrete powder.\n\nTwo water fountains with "
        "4 stone pedestals each.\n\nPlayer-run: you place and mine.",
        "BRING\n\nConcrete powder (craft: 4 sand + 4 gravel + 1 dye).\nA pickaxe.\n\nRate: as fast as you "
        "can place and mine - about 1 block a second.",
        "SETUP\n\n1. Let the colony builder finish: it places the water in both fountain tops. Water must fall "
        "into each pit.\n2. Place powder on a pedestal next to the falling water.",
        "3. It turns into concrete at once.\n4. Mine it, place the next one.\n\nFaster: fill all 8 pedestals, "
        "then mine them all.",
        "HOW IT WORKS\n\nConcrete powder that touches water hardens. The water falls from a sealed source into a "
        "small pit, so it never spreads onto the floor.\n\nTIP: never break the stone caps on top.",
    ])
    # water columns stand (falling water in both column cells and the pit), pedestal cells stay dry
    d.farm_test(expect={}, ticks=1200,
                blocks=[(fx, y, 6, "minecraft:water") for fx in (4, 10) for y in (2, 3, 4, 5)]
                + [(fx, 3, z, "minecraft:air") for fx in (4, 10) for z in (5, 7)]
                + [(fx, 2, z, "minecraft:air") for fx in (2, 6, 8, 12) for z in (6,)])
    return d
