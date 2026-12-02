"""
Farmworks crafting stations (decorations/craftfarms/): auto bakery, nugget compactor, item sorter, super smelter.
Vanilla Java 1.21.1 mechanics, checked against the decompiled 1.21.1 code (CrafterBlock / CrafterBlockEntity,
ComparatorBlock, RedStoneWireBlock, HopperBlockEntity).

Block-state conventions used here:
  comparator  facing = the side its INPUT is on (DiodeBlock reads pos.relative(facing)); output on the opposite side.
              mode=subtract: out = back - max(side); compare: out = back unless side > back.
  hopper      facing = output direction (down / sideways, never up); enabled=false while powered (locked).
  crafter     orientation = <front>_<top>; the front is where the result goes (into a container there, else dropped).
  redstone_wire  connections are recomputed by the game when it signals; the ones written here are what it shows.

THE CRAFTER PATTERN PROBLEM. A crafter's recipe grid is simply what is in its 9 slots; locked ("disabled") slots
live in the block entity (int array "disabled_slots"). The colony builder may or may not copy that NBT, and the farm
test places bare block states (no block-entity data at all). So none of these stations relies on locked slots:
  * a hopper fills a crafter EVENLY - CrafterBlockEntity.canPlaceItem refuses a slot while a later free slot is
    empty (smallerStackExist), so items go to slot 0, 1, 2, ... one by one;
  * a comparator reading a crafter outputs the number of non-empty (or locked) slots (getRedstoneSignal);
  * so "craft when N slots are filled" makes the recipe without any preset pattern:
        N = 3  ->  wheat in slots 0,1,2 = the top row = BREAD
        N = 9  ->  9 nuggets = ingot, 9 ingots = block (any 3x3 recipe)
    The comparator's signal runs B (strongly powered block) -> dust on B -> dust on X (one up) -> dust on top of
    the crafter (one down); every dust step costs 1, so the crafter sees (signal - 2). For N = 3 the comparator
    compares (3 - 2 = 1 at the third item, 0 before). For N = 9 it subtracts a constant 6 (a second comparator
    reading a COMPOSTER at level 6 into its side): 9 - 6 - 2 = 1, 8 items -> 0.
    The crafter fires on the rising edge (TRIGGERED), crafts 4 game ticks later; the hopper feeding it moves one
    item per 8 ticks, so the grid is crafted and empty again before the next item arrives.
  The player must NOT lock any crafter slot (a locked slot counts in the comparator signal) - the signs say so.
"""
from hm import Design, design, AIR

SB = "stone_bricks"
CB = "cobblestone"
LOG = "stripped_spruce_log"
PA = "polished_andesite"
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


def logb(axis="y"):
    return f"{LOG}[axis={axis}]"


def lantern(d, x, y, z, hanging=True):
    d.set(x, y, z, f"lantern[hanging={'true' if hanging else 'false'},waterlogged=false]")


def chest(facing="north"):
    return f"chest[facing={facing},type=single,waterlogged=false]"


def hopper(f):
    return f"hopper[enabled=true,facing={f}]"


def comparator(facing, mode="compare"):
    return f"comparator[facing={facing},mode={mode},powered=false]"


def wire(n="none", e="none", s="none", w="none"):
    return f"redstone_wire[east={e},north={n},power=0,south={s},west={w}]"


WIRE_X = wire(e="side", w="side")
WIRE_Z = wire(n="side", s="side")


def crafter(front="down", top="north"):
    o = f"{front}_{top}" if front in ("down", "up") else f"{front}_up"
    return f"crafter[crafting=false,orientation={o},triggered=false]"


# ------------------------------------------------------------------------------------------------ the shed
def shed(d, X1, Z1, X2, Z2, top, door_x, floor="smooth_stone", windows_front=(), windows_side=(), win_y=(3, 4)):
    """Stone-brick plinth, cobble walls with stripped-spruce posts and a log beam on top, gable roof (ridge along x)
    with spruce gable ends, spruce door in the north wall."""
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
    for (x, z) in list(windows_front) + list(windows_side):
        for y in win_y:
            d.set(x, y, z, "glass_pane")
    d.door(door_x, gy + 1, Z1, "south", "spruce")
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


def tie_beams(d, xs, z1, z2, y, lamps=True):
    for x in xs:
        for z in range(z1, z2 + 1):
            d.set(x, y, z, logb("z"))
        if lamps:
            lantern(d, x, y - 1, (z1 + z2) // 2)


# ------------------------------------------------------------------------------------------------ crafter module
def crafter_module(d, x0, y0, z0, need, front="down", top="north", lamp=True):
    """Crafter C at (x0,y0,z0) that crafts as soon as `need` (3 or 9) of its slots are filled (see module doc).

        C  (x0,  y0,  z0)    crafter, result out of `front`
        K  (x0+1,y0,  z0)    comparator facing west (reads C), compare (need 3) / subtract (need 9)
        B  (x0+2,y0,  z0)    redstone lamp, strongly powered by K (lights while the crafter fires)
        X  (x0+1,y0+1,z0)    block on top of K
        D1 (x0+2,y0+1,z0)    dust on B: K-6/K;  D2 (x0+1,y0+2,z0) dust on X: -1;  D3 (x0,y0+1,z0) dust on C: -2
      need 9 only:
        K2 (x0+1,y0,z0-1)    comparator facing north reading the composter, output south into K's side (6)
        CP (x0+1,y0,z0-2)    composter[level=6] - the constant
    Feed: a hopper on the west (x0-1,y0,z0) facing east. Never a hopper UNDER a crafter: it would pull items back
    out of the grid (the crafter does not refuse extraction) - results go into a barrel below or sideways into a
    hopper. Keep air / plain blocks at
    (x0+3,y0+1,z0), (x0+1,y0,z0+1), (x0+2,y0,z0+-1), (x0+3,y0,z0), and nothing powered next to C."""
    d.set(x0, y0, z0, crafter(front, top))
    d.set(x0 + 1, y0, z0, comparator("west", "subtract" if need == 9 else "compare"))
    d.set(x0 + 1, y0 - 1, z0, PA)
    d.set(x0 + 2, y0, z0, "redstone_lamp[lit=false]" if lamp else PA)
    d.set(x0 + 2, y0 - 1, z0, PA)
    d.set(x0 + 1, y0 + 1, z0, PA)
    d.set(x0 + 2, y0 + 1, z0, wire(e="side", w="up"))
    d.set(x0 + 1, y0 + 2, z0, WIRE_X)
    d.set(x0, y0 + 1, z0, wire(e="up", w="side"))
    for (x, y) in ((x0 + 2, y0 + 2), (x0, y0 + 2)):        # the dust steps need air above the lower dust
        d.set(x, y, z0, AIR)
    if need == 9:
        d.set(x0 + 1, y0, z0 - 1, comparator("north"))
        d.set(x0 + 1, y0 - 1, z0 - 1, PA)
        d.set(x0 + 1, y0, z0 - 2, "composter[level=6]")
        d.set(x0 + 1, y0 - 1, z0 - 2, PA)


# ================================================================================================ auto bakery
@design("autobread")
def autobread(pack, rel, L):
    """Auto bakery: wheat chest -> hopper -> crafter that fires at 3 filled slots (= top row = bread) -> barrel.

    Per bench (x0 = 4 and 10): wheat chest (x0-1,4,6) over the feed hopper (x0-1,3,6) -> crafter (x0,3,6) facing
    down into the bread barrel (x0,2,6). Comparator (x0+1,3,6) reads the crafter; dust (x0+2,4,6) -> (x0+1,5,6) ->
    (x0,4,6) on the crafter = signal - 2, so the crafter fires exactly when the third wheat lands in slot 2."""
    d = Design(pack, rel, size=(15, 12, 12), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 13, 9, 6
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (10, Z1), (11, Z1)],
         windows_side=[(X1, 4), (X2, 4)])
    # back counter along the south wall
    d.fill(2, 2, 7, 12, 2, 8, SB)
    d.fill(2, 3, 8, 12, 5, 8, CB)
    for x in range(2, 13):
        d.set(x, 2, 7, PA)
    ins = []
    for x0 in (4, 10):
        hx = x0 - 1
        crafter_module(d, x0, 3, 6, 3)
        d.set(hx, 3, 6, hopper("east"))
        d.set(hx, 2, 6, SB)
        d.set(hx, 4, 6, chest("north"))
        ins.append((hx, 4, 6))
        d.set(x0, 2, 6, "barrel[facing=north,open=false]")
        d.tag(x0, 2, 6, "farm_output")
        d.set(x0 + 1, 2, 6, SB)
        d.set(x0 + 2, 2, 6, SB)
        d.set(x0 + 3, 2, 6, SB) if x0 + 3 < X2 else None
        d.set(x0 + 3, 3, 6, "glass") if x0 + 3 < X2 else None
        # labels hang on solid blocks only (the old sign hung on the comparator and would pop off in game)
        label(d, x0 + 1, 4, 5, "north", ["WHEAT IN ->", "the chest", "BREAD OUT:", "barrel, low ->"])
        label(d, x0 + 2, 3, 5, "north", ["NEVER lock a", "crafter slot!", "Lamp flashes =", "bread made"])
    d.set(2, 2, 6, SB)
    d.set(2, 3, 6, "glass")
    # front corners: work bench and a smoker
    d.set(2, 2, 3, "crafting_table")
    d.set(2, 2, 4, "barrel[facing=up,open=false]")
    d.set(12, 2, 3, "smoker[facing=west,lit=false]")
    d.set(12, 2, 4, "hay_block[axis=y]")
    d.set(12, 3, 4, "hay_block[axis=y]")
    tie_beams(d, (7,), 3, 8, top)
    approach(d, cx, Z1, [["AUTO BAKERY", "Automatic", "Makes: bread"],
                         ["BRING:", "wheat", "(3 wheat =", "1 bread)"],
                         ["1. Put wheat in", "a high chest on", "the back bench", "2. Wait"],
                         ["NEVER lock a", "crafter slot:", "the recipe is", "automatic"],
                         ["OUTPUT: bread", "in the barrel", "under each", "crafter"]])
    d.guide_book(9, 2, 3, "west", "Auto Bakery", [
        "AUTO BAKERY\n\nMakes: bread from wheat, automatically.\n\nTwo benches, each: wheat chest -> hopper "
        "-> crafter -> barrel.\n\nRate: about 1 bread every 1.5 s per bench.",
        "BRING\n\nWheat. 3 wheat make 1 bread, so 64 wheat give 21 bread.\n\nNothing else: no fuel, no "
        "recipe to set up.",
        "SETUP\n\n1. Put wheat into the high chest on a bench (right of each crafter).\n2. Bread drops into "
        "the barrel under the crafter.\n3. Take the bread from the barrel.",
        "HOW IT WORKS\n\nThe hopper fills the crafter's slots one by one. A comparator counts the filled slots: "
        "at 3 (the top row) it powers the crafter, which crafts bread into the barrel. The lamp flashes.",
        "TIPS\n\n- NEVER lock (click) a crafter slot: the count goes wrong and it stops.\n- Only wheat in the "
        "chests.\n- Stuck? Empty the crafter by hand and refill the chest.",
    ])
    d.farm_test(expect={"minecraft:bread": 60}, ticks=2400,
                inputs={p: [("minecraft:wheat", 64), ("minecraft:wheat", 64)] for p in ins})
    return d


# ================================================================================================ compactor
@design("compactor")
def compactor(pack, rel, L):
    """Nugget compactor: two lines (iron, gold) of two crafters each that fire when all 9 slots are filled.

    Line at x = a (a = 2 iron, a = 10 gold):
        nugget chest (a,5,6) -> hopper (a,4,6) -> crafter C1 (a+1,4,6) [9 nuggets -> ingot] facing south into the
        hopper (a+1,4,7) -> chain (a+1,3,7..9) -> crafter C2 (a+2,3,9) [9 ingots -> block] down into the block
        barrel (a+2,2,9),
        opened from the back aisle (z10). An ingot chest (a+1,4,9) over the last chain hopper feeds C2 directly.
    Each crafter has the subtract comparator + composter(level 6) circuit described at the top of the file."""
    d = Design(pack, rel, size=(19, 13, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 17, 12, 7
    cx = 9
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (14, Z1), (15, Z1)],
         windows_side=[(X1, 4), (X2, 4), (X1, 9), (X2, 9)])
    ins = {}
    for a, metal in ((2, "iron"), (10, "gold")):
        # stage 1: nuggets -> ingot
        crafter_module(d, a + 1, 4, 6, 9, front="south")      # out sideways: a hopper UNDER a crafter would
        d.set(a + 1, 4, 7, hopper("down"))                    # pull the nuggets back out of its grid
        d.set(a + 1, 3, 6, PA)
        d.set(a, 4, 6, hopper("east"))
        d.set(a, 3, 6, PA)
        d.set(a, 2, 6, SB)
        d.set(a, 5, 6, chest("north"))
        ins[(a, 5, 6)] = [(f"minecraft:{metal}_nugget", 64)] * 3
        # chain down to stage 2
        for z in (7, 8):
            d.set(a + 1, 3, z, hopper("south"))
        for z in (6, 7, 8):
            d.set(a + 1, 2, z, SB)
        d.set(a + 1, 3, 9, hopper("east"))
        d.set(a + 1, 2, 9, SB)
        d.set(a + 1, 4, 9, chest("south"))
        ins[(a + 1, 4, 9)] = [(f"minecraft:{metal}_ingot", 27)]
        # stage 2: ingots -> block
        crafter_module(d, a + 2, 3, 9, 9)
        d.set(a + 2, 2, 9, "barrel[facing=south,open=false]")
        d.tag(a + 2, 2, 9, "farm_output")
        # glass screens around the redstone
        d.set(a + 5, 2, 9, SB)
        d.set(a + 5, 3, 9, "glass")
        d.set(a + 2, 2, 8, SB)
        d.set(a + 2, 3, 8, "glass")
        label(d, a, 3, 5, "north", [f"INPUT: {metal.upper()}", "nuggets in the", "chest above", "(9 = 1 ingot)"])
        label(d, a + 3, 3, 5, "north", ["NEVER lock a", "crafter slot!", "9 filled =", "auto craft"])
        label(d, a + 5, 3, 10, "south", ["<- OUTPUT:", f"{metal} blocks:", "low barrel", "ingot: hi chest"])
    # back aisle z = 10..11, reached along the middle corridor (x 8..9)
    label(d, 9, 3, 11, "north", ["BACK AISLE", "barrels: blocks", "high chests:", "spare ingots in"])
    d.set(9, 2, 11, "crafting_table")
    tie_beams(d, (9,), 3, 11, top)
    approach(d, cx, Z1, [["NUGGET", "COMPACTOR", "Automatic", "Makes: blocks"],
                         ["BRING: iron or", "gold nuggets", "(or ingots)"],
                         ["1. Nuggets into", "the high chest:", "iron right,", "gold left"],
                         ["2. Ingots? Put", "them in the", "high chest in", "the back aisle"],
                         ["OUTPUT: blocks", "in the barrels", "in the back", "aisle"]])
    d.guide_book(7, 2, 3, "east", "Nugget Compactor", [
        "NUGGET COMPACTOR\n\nMakes: iron and gold blocks from nuggets (nuggets -> ingots -> blocks), "
        "automatically.\n\nRate: about 1 ingot every 4 s per line.",
        "BRING\n\nIron and/or gold nuggets (from a gold or iron farm, or smelted tools and armour).\nSpare "
        "ingots work too.\n\nNo fuel needed.",
        "SETUP\n\n1. Nuggets: into the high chest at the front of a line (iron: right, gold: left as you come "
        "in).\n2. Ingots: into the high chest in the back aisle.\n3. Blocks fill the barrels in the back aisle.",
        "HOW IT WORKS\n\nA hopper fills a crafter slot by slot. A comparator counts the filled slots; at 9 the "
        "crafter crafts (9 nuggets = ingot, 9 ingots = block). The ingots run on through hoppers to the 2nd "
        "crafter.",
        "TIPS\n\n- NEVER lock a crafter slot: it then crafts wrong or stops.\n- Don't use the composters: their "
        "level is part of the counter.\n- Fewer than 9 left? They wait for more.",
    ])
    d.farm_test(expect={"minecraft:iron_block": 4, "minecraft:gold_block": 4}, ticks=3000, inputs=ins)
    return d


# ================================================================================================ item sorter
SORT = [("iron_ingot", "Iron ingots"), ("gold_ingot", "Gold ingots"), ("copper_ingot", "Copper ingots"),
        ("coal", "Coal"), ("redstone", "Redstone")]


@design("itemsorter")
def itemsorter(pack, rel, L):
    """Hopper-line item sorter, 41-item filter technique, five sorted chests plus an overflow chest.

    Stream: input chest (1,6,6) -> hopper line (1..16,5,6) facing east -> (17,5..3,6) down -> overflow chest.
    One slice per sorted item at x = 2, 5, 8, 11, 14 (z6 = filter row, chests face the north aisle):
        F  (x,4,6)    filter hopper under the stream, facing north (into air: it never pushes). Holds 41 of the
                      item in slot 1 and one filler in each other slot, so it only accepts that item.
                      Comparator signal = 1 + 14*(41+4)/320 = 2 (floor); with a 42nd item 3.
        G  (x,3,6)    hopper under F, facing down into the chest (x,2,6); LOCKED normally, pulls 1 when unlocked.
        K' (x,4,7)    comparator facing north, reads F -> dust (x,4,8) [s] -> (x+1,3,8) [s-1] -> (x+1,3,7) [s-2]
                      -> side of K.
        K  (x+1,3,6)  comparator facing east, SUBTRACT, back = composter[level=1] at (x+2,3,6), output west into G:
                      out = 1 - (s-2)  ->  1 (G locked) while F holds 41, 0 (G unlocked) when the 42nd arrives;
                      G takes that one item (slot 1 first) and locks again. No torch, so no torch burn-out.
    Filler items: any item that never travels down the line (a renamed stick); the test uses plain sticks."""
    d = Design(pack, rel, size=(19, 13, 11), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 0, 2, 18, 9, 7
    cx = 9
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (14, Z1), (15, Z1)],
         windows_side=[(X1, 4), (X2, 4)])
    # the stream
    for x in range(1, 17):
        d.set(x, 5, 6, hopper("east"))
    d.set(1, 6, 6, chest("north"))
    d.set(1, 4, 6, PA)
    d.set(1, 3, 6, PA)
    d.set(1, 2, 6, SB)
    for y in (5, 4, 3):
        d.set(17, y, 6, hopper("down"))
    d.set(17, 2, 6, chest("north"))
    inputs = {}
    for i, (item, name) in enumerate(SORT):
        x = 2 + 3 * i
        d.set(x, 4, 6, hopper("north"))                       # F
        d.set(x, 3, 6, hopper("down"))                        # G
        d.set(x, 2, 6, chest("north"))
        d.tag(x, 2, 6, "farm_output")
        d.set(x, 4, 7, comparator("north"))                   # K'
        d.set(x, 3, 7, PA)
        d.set(x, 4, 8, wire(n="side", e="side"))             # D1
        d.set(x, 3, 8, PA)
        d.set(x + 1, 3, 8, wire(n="side", w="up"))           # D2
        d.set(x + 1, 2, 8, PA)
        d.set(x + 1, 3, 7, WIRE_Z)                            # D3
        d.set(x + 1, 2, 7, PA)
        d.set(x + 1, 3, 6, comparator("east", "subtract"))    # K
        d.set(x + 1, 2, 6, SB)
        d.set(x + 2, 3, 6, "composter[level=1]")
        d.set(x + 2, 2, 6, SB)
        d.set(x + 1, 4, 6, "chiseled_stone_bricks")
        d.set(x + 2, 4, 6, "glass")
        label(d, x + 1, 4, 5, "north", [name.upper(), "-> chest below", "filter hopper:", "41 + 4 sticks"])
        inputs[(x, 4, 6)] = [(f"minecraft:{item}", 41)] + [("minecraft:stick", 1)] * 4
    # input chest platform: two steps up so the chest over the stream is in reach
    d.set(1, 2, 5, "spruce_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]")
    d.set(1, 2, 4, "spruce_planks")
    mix = []
    for _ in range(3):
        for item, _l in SORT:
            mix.append((f"minecraft:{item}", 8))
        mix.append(("minecraft:cobblestone", 8))
    inputs[(1, 6, 6)] = mix
    # aisle furniture + the filter list
    tie_beams(d, (6, 12), 3, 8, top)
    approach(d, cx, Z1, [["ITEM SORTER", "Automatic", "Sorts 5 items", "+ overflow"],
                         ["BRING: items", "to sort. Setup:", "41 of each +", "20 named sticks"],
                         ["1. Each filter", "hopper: 41 of", "its item in", "slot 1"],
                         ["2. Slots 2-5:", "1 named stick", "each. 3. Fill", "the top chest"],
                         ["OUTPUT: sorted", "chests below", "the signs. The", "rest: far left"]])
    label(d, 1, 4, 3, "east", ["INPUT: steps", "up to the top", "chest: put the", "mixed items in"])
    label(d, 16, 4, 5, "north", ["<- OVERFLOW", "chest: all", "other items"])
    d.guide_book(7, 2, 3, "east", "Item Sorter", [
        "ITEM SORTER\n\nSorts iron ingots, gold ingots, copper ingots, coal and redstone into 5 chests. "
        "Everything else goes to the overflow chest.\n\nAutomatic once the filters are set.",
        "BRING\n\n41 of each item to sort (205 in all) and 20 sticks renamed in an anvil (e.g. \"filter\").\n\n"
        "Then: the items you want sorted.",
        "SETUP (each filter)\n\nThe filter hopper is the one just under the line, beside each sign.\n1. Slot 1: "
        "41 of its item.\n2. Slots 2-5: 1 renamed stick each.",
        "3. Climb the steps on the right as you come in and fill the chest on top of the line.\n4. Items run "
        "along the hopper line; each filter pulls its own item into the chest below it.",
        "HOW IT WORKS\n\nA comparator watches each filter hopper. When a 42nd item arrives, the hopper under "
        "the filter unlocks for a moment and takes one item down into the chest.",
        "TIPS\n\n- Renamed sticks never match a real item.\n- To sort something else, swap the 41 in slot 1.\n"
        "- Never more than 41 in slot 1.\n- Empty the overflow chest (far left) often.",
    ])
    d.farm_test(expect={f"minecraft:{item}": 20 for item, _l in SORT}, ticks=2400, inputs=inputs)
    return d


# ================================================================================================ super smelter
@design("supersmelter")
def supersmelter(pack, rel, L):
    """Nine-furnace super smelter with even distribution (the end-of-line trick of ilmango's smelter).

    Furnaces F (x,2,6), x = 3..11, facing north (the aisle). Per furnace x = 3..10:
        T (x,4,6)  input line, hoppers facing east;  D (x,3,6) hopper facing down into F, pulls from T
        L (x,3,7)  fuel line, hoppers facing east;   G (x,2,7) hopper facing north into F's side (fuel slot)
        O (x,1,6)  hopper under F (pulls the result), output line facing east (in the floor)
        B (x,3,5) block with dust on top (x,4,5): powered -> locks D;  C (x,2,8) block with dust (x,3,8): locks G
    End of the lines (x = 11): E (11,4,6) and L9 (11,3,7) face down into D9 / G9, which are never locked, so they
    feed the ninth furnace and keep the line ends draining.
    Comparator K (12,4,6, facing west) reads E -> Q (13,4,6) -> redstone wall torch (14,4,6) on Q (inverter) ->
    dust (14,3,6) under it -> north route (14..11,3,5) up onto the B row; south route (14,3,7..8),(13..11,3,8) onto
    the C row ((11,2,8) is glass so G9 is not locked).
    Torch lit (E empty) = every D and G locked, the lines stream on to the end. When the first item reaches E the
    torch goes out and all D/G hoppers unlock for ~8 ticks: each takes the item that is in its T/L hopper right then
    (one per furnace) and E drains into furnace 9; E empty -> locked again. One cycle per stream front (~70 ticks),
    so the torch toggles far below the burn-out rate. Output: O line -> (12,1,6) north -> (12,1,5) north ->
    output barrel (12,1,4) set in the aisle floor."""
    d = Design(pack, rel, size=(18, 13, 12), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 16, 10, 7
    cx = 7
    shed(d, X1, Z1, X2, Z2, top, cx, windows_front=[(3, Z1), (4, Z1), (11, Z1), (12, Z1)],
         windows_side=[(X1, 4), (X2, 4)])
    xs = range(3, 12)
    for x in xs:
        d.set(x, 2, 6, "furnace[facing=north,lit=false]")
        d.set(x, 1, 6, hopper("east"))
        d.set(x, 2, 7, hopper("north"))
        if x <= 11:
            d.set(x, 2, 5, AIR)
            d.set(x, 1, 5, AIR)                             # 1-deep service trench in front of the furnaces
            d.set(x, 0, 5, SB)
    d.set(2, 1, 5, AIR)                                     # step down into the trench at its west end
    d.set(2, 0, 5, SB)
    for x in range(3, 11):
        d.set(x, 4, 6, hopper("east"))
        d.set(x, 3, 6, hopper("down"))
        d.set(x, 3, 7, hopper("east"))
        d.set(x, 3, 5, PA)                                  # B
        d.set(x, 4, 5, WIRE_X)
        d.set(x, 2, 8, PA)                                  # C
        d.set(x, 3, 8, WIRE_X)
    # line ends: E drops straight into furnace 9 (raised one block) - a hopper under E would pull its item out at
    # once and the comparator would never see it; L9 feeds furnace 9's fuel slot from the side.
    d.set(11, 4, 6, hopper("down"))                         # E
    d.set(11, 3, 6, "furnace[facing=north,lit=false]")      # F9
    d.set(11, 2, 6, hopper("down"))                         # F9's output hopper -> O line
    d.set(11, 3, 7, hopper("north"))                        # L9
    d.set(11, 2, 7, SB)
    d.set(12, 4, 6, comparator("west"))                     # K
    d.set(12, 3, 6, PA)
    d.set(13, 4, 6, PA)                                     # Q
    d.set(14, 4, 6, "redstone_wall_torch[facing=east,lit=true]")
    d.set(14, 3, 6, WIRE_Z)
    d.set(14, 2, 6, PA)
    # north route onto the B row: (14,3,5) -> (12,3,5) -> up onto S (11,3,5) -> (11,4,5) -> B row dust
    d.set(14, 3, 5, wire(s="side", w="side"))
    d.set(13, 3, 5, WIRE_X)
    d.set(12, 3, 5, wire(e="side", w="up"))
    d.set(11, 3, 5, PA)                                     # S
    d.set(11, 4, 5, WIRE_X)
    d.set(12, 2, 5, "glass")                                # glass: no power into the output hopper below
    for x in (13, 14):
        d.set(x, 2, 5, PA)
    for x in (12, 13, 14):
        d.set(x, 4, 5, AIR)
    # south route onto the C row
    d.set(14, 3, 7, WIRE_Z)
    d.set(14, 3, 8, wire(n="side", w="side"))
    for x in (11, 12, 13):
        d.set(x, 3, 8, WIRE_X)
    d.set(11, 2, 8, "glass")
    for x in (12, 13):
        d.set(x, 2, 8, PA)
    d.set(14, 2, 7, PA)
    d.set(14, 2, 8, PA)
    # output: in the floor to a barrel in the aisle
    d.set(12, 1, 6, hopper("north"))
    d.set(12, 1, 5, hopper("north"))
    d.set(12, 1, 4, "barrel[facing=up,open=false]")
    d.tag(12, 1, 4, "farm_output")
    # input chest over T1; fuel chest over an extra fuel hopper L0 (2,3,7) so it can be reached past the T line
    d.set(3, 5, 6, chest("north"))
    d.set(2, 3, 7, hopper("east"))                          # L0
    d.set(2, 2, 7, PA)
    d.set(2, 4, 7, chest("north"))
    d.set(2, 3, 8, AIR)                                     # the C-row dust ends here: keep air (else L0 locks)
    label(d, 2, 3, 3, "east", ["INPUT chests:", "top: to smelt", "low, behind:", "coal / fuel"])
    label(d, 3, 3, 4, "north", ["INPUT ^", "chest on top:", "ore, sand,", "raw food..."])
    d.set(2, 5, 6, logb())                                  # post over the fuel nook, carries the fuel label
    label(d, 2, 5, 5, "north", ["FUEL v", "coal in the", "low chest", "behind here"])
    label(d, 13, 3, 3, "south", ["<- OUTPUT", "barrel in the", "floor"])
    tie_beams(d, (5, 9), 3, 9, top)
    approach(d, cx, Z1, [["SUPER SMELTER", "Automatic", "9 furnaces", "at once"],
                         ["BRING: things", "to smelt (ore,", "sand, food...)", "+ coal / fuel"],
                         ["1. Items: top", "chest on the", "hopper line", "(right side)"],
                         ["2. Fuel: low", "chest behind", "the line, by", "the right wall"],
                         ["OUTPUT:", "barrel in the", "floor, left", "inside"]])
    d.guide_book(15, 2, 4, "west", "Super Smelter", [
        "SUPER SMELTER\n\nSmelts with 9 furnaces at once: raw metal, ore, sand, cobble, logs, raw food...\n\n"
        "Rate: 9 items every 10 s (about 1 a second).",
        "BRING\n\nThe things to smelt.\nFuel: coal or charcoal (1 coal = 8 items), or anything else that "
        "burns.\n\nNothing else.",
        "SETUP\n\n1. Items into the chest on top of the hopper line (front, right side).\n2. Fuel into the low "
        "chest behind the line, by the right wall.\n3. Collect from the barrel in the floor.",
        "HOW IT WORKS\n\nItems and fuel run along two hopper lines. When the first item reaches the end of the "
        "line, every furnace takes one item at the same time, so all 9 get the same share.",
        "TIPS\n\n- No fuel in the top chest, no items in the fuel chest.\n- The trench in front lets you reach "
        "the furnaces.\n- Empty the barrel: when it is full everything stops.",
    ])
    d.farm_test(expect={"minecraft:iron_ingot": 80}, ticks=5000,
                inputs={(3, 5, 6): [("minecraft:raw_iron", 64), ("minecraft:raw_iron", 64)],
                        (2, 4, 7): [("minecraft:coal", 64)]})
    return d
