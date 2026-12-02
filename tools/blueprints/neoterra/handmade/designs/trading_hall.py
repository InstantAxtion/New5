"""
Farmworks villager trading hall (decorations/trading/tradinghall), Minecraft Java 1.21.1, vanilla mechanics only.

LAYOUT (x east, z south; ground y=1, hall floor walk level y=3 in the corridor, y=2 in the loading hall)
  * Trading corridor x=9..23, z=9..11 (floor blocks y=2, walk y=3, ceiling y=7).
  * 14 trading cells, 7 on each side (cells at even x=10..22): villager space 1x1x2 at (x,3..4,7) north /
    (x,3..4,13) south. The cell's WORKSTATION is the lower half of the cell front (x,3,8) / (x,3,12); above it
    (x,4,8) is the trading window, above that a solid lintel (x,5,8). The villager can't climb onto the
    workstation (only one free block above it) and can't fit through the 1-high window. Cells are separated by
    stripped-log / stone pillars at odd x. The villager stands Manhattan distance 1 from its own workstation (it
    reaches and uses it: claims it, works at it and restocks) and >= 3 from every other workstation, so each one can
    only take its own cell's job.
  * 15th cell = ZOMBIE CURING cell at the east end of the corridor: villager space (25,3..4,10), workstation
    (lectern) (24,3,10) in the corridor end wall, window (24,4,10). The zombie cell (25,2..3,11) is right next to
    it (floor one block lower). Between them at head height an IRON TRAPDOOR (25,4,11) hangs open (vertical plate on
    the north side of the zombie cell) while the lever (23,4,11) is ON = wall, no line of sight, the zombie can't
    hit. Lever OFF -> the trapdoor closes to a thin plate at the top of its block (y 4.81..5.0, above the zombie's
    head, below the villager's head) -> line of sight is clear and the zombie (melee reach ~0.83 around its box)
    hits the villager next to it. Neither can cross: the zombie can't step up 1 block under the plate / past it,
    the villager can't drop into the low zombie cell. The zombie gets in through a 1-wide roofed lane from a fence
    gate in the south wall (25,2,17) (zombies can't open fence gates). Roofed everywhere: no sunlight.
  * GALLERIES (walk level y=5, floor y=4) behind each row of cells (z=4..5 north, z=15..16 south) joined by a
    bridge at the east end (x=24..27). Over every cell is an open drop hole (x,5..6,7) reached from the gallery
    only through a FENCE GATE (x,5,6) / (x,5,14) (villagers can't open fence gates; fences around each hole).
    Loading: a jobless villager let out on the gallery looks for a free workstation within 48 blocks that it can
    path to (AcquirePoi). Only the cells whose gate is OPEN are reachable: it walks through the gate and drops 2
    blocks into the cell, takes the job, and can't climb back (the gallery is 2 blocks above the cell floor).
    The curing cell has the same gate/hole at (26,5,10)/(25,5,10) on the bridge.
  * VILLAGER LIFT (minecart): in the loading hall (west part, x=2..7) a rail starts in the SW corner: launcher =
    powered rail (2,2,16) with the wall behind it, powered by the stone button (2,3,16) above it; a plain rail
    (3,2,16) isolates it from the ramp; three ascending powered rails (4,2,16),(5,3,16),(6,4,16) on redstone blocks
    and a powered rail (7,5,16) take the cart up to the south gallery; the ACTIVATOR rail (8,5,16) on a redstone
    block is always powered and ejects the passenger: the cart moves east, the first dismount side (south) is the
    outer wall, so the villager is put on the gallery floor north of the rail (8,5,15). The empty cart stops at the
    bumper (10,5,16).

Rails (Java): rail shape ascending_east = rises toward the east. Powered rails pass power along up to 8 rails; the
launcher is separated from the always-powered ramp by the plain rail (3,2,16). Fence gate facing = the way you walk
through. Iron trapdoor: powered -> open; open + facing=south = plate on the NORTH edge of its block.
No bed is needed for trading or restocking (a villager restocks at its workstation during work hours).
"""
from hm import Design, design, AIR
from designs.farms_animals import board, label, guide

SB = "stone_bricks"
CB = "cobblestone"
PL = "spruce_planks"
MASS = "stone_bricks"


def logb(axis="y"):
    return f"stripped_spruce_log[axis={axis}]"


def slab(b, t="bottom"):
    return f"{b}_slab[type={t},waterlogged=false]"


def stair(b, facing, half="bottom"):
    return f"{b}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"


def lantern(d, x, y, z, hanging=True):
    d.set(x, y, z, f"lantern[hanging={'true' if hanging else 'false'},waterlogged=false]")


FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


def gate(facing):
    return f"spruce_fence_gate[facing={facing},in_wall=false,open=false,powered=false]"


# north row (facing the corridor = south) and south row (facing north): workstation, job sign
NORTH = [("lectern[facing=south,has_book=false,powered=false]", ["LIBRARIAN", "lectern:", "enchanted", "books"]),
         ("lectern[facing=south,has_book=false,powered=false]", ["LIBRARIAN", "lectern:", "enchanted", "books"]),
         ("brewing_stand[has_bottle_0=false,has_bottle_1=false,has_bottle_2=false]",
          ["CLERIC", "brewing stand:", "ender pearls,", "xp bottles"]),
         ("blast_furnace[facing=south,lit=false]", ["ARMORER", "blast furnace:", "diamond", "armour"]),
         ("smithing_table", ["TOOLSMITH", "smithing table", "diamond tools"]),
         ("grindstone[face=floor,facing=south]", ["WEAPONSMITH", "grindstone:", "diamond sword", "and axe"]),
         ("composter[level=0]", ["FARMER", "composter:", "sell crops,", "golden carrot"])]
SOUTH = [("fletching_table", ["FLETCHER", "fletching tbl:", "sell sticks,", "tipped arrows"]),
         ("cartography_table", ["CARTOGRAPHER", "cartography", "table: maps,", "banners"]),
         ("stonecutter[facing=north]", ["MASON", "stonecutter:", "sell clay,", "quartz, terra."]),
         ("smoker[facing=north,lit=false]", ["BUTCHER", "smoker:", "sell meat,", "kelp, berries"]),
         ("cauldron", ["LEATHERWORKER", "cauldron:", "sell leather,", "saddle, armour"]),
         ("loom[facing=north]", ["SHEPHERD", "loom: sell", "wool, buy", "beds, banners"]),
         ("barrel[facing=north,open=false]", ["FISHERMAN", "barrel: sell", "fish, string,", "coal"])]
CELLS_X = [10, 12, 14, 16, 18, 20, 22]


@design("tradinghall")
def tradinghall(pack, rel, L):
    d = Design(pack, rel, size=(30, 17, 21), gy=1, paving="grass_block[snowy=false]")
    X1, X2, Z1, Z2 = 1, 28, 3, 17

    # ---------------------------------------------------------------- shell: plinth, cobble walls, posts, ceiling
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            edge = x in (X1, X2) or z in (Z1, Z2)
            d.set(x, 1, z, SB if edge else "smooth_stone")
            for y in range(2, 7):
                d.set(x, y, z, (SB if y == 2 else CB) if edge else AIR)
            d.set(x, 7, z, PL)
    posts = [(X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2)]
    posts += [(x, z) for x in (5, 9, 13, 17, 21, 24) for z in (Z1, Z2)]
    posts += [(x, z) for x in (X1, X2) for z in (7, 10, 13)]
    for (x, z) in posts:
        for y in range(2, 7):
            d.set(x, y, z, logb())
    for x in range(X1, X2 + 1):
        for z in (Z1, Z2):
            d.set(x, 7, z, logb("x"))
    for z in range(Z1 + 1, Z2):
        for x in (X1, X2):
            d.set(x, 7, z, logb("z"))
    # gallery windows (y=5..6) in the long walls, hall windows in the west wall
    for z in (Z1, Z2):
        for x in range(X1 + 1, X2):
            if (x, z) not in posts and d.get(x, 5, z).endswith("cobblestone"):
                if not any((x + a, z) in posts for a in (-1, 1)):
                    d.set(x, 5, z, "glass_pane")
                    d.set(x, 6, z, "glass_pane")
    for z in (5, 8, 12):
        for y in (4, 5):
            d.set(X1, y, z, "glass_pane")
            d.set(X2, y, z, "glass_pane")

    # ---------------------------------------------------------------- cell block mass (x=9..27, z=4..16)
    d.fill(9, 2, 4, 27, 4, 16, MASS)
    d.fill(8, 2, 4, 8, 6, 16, SB)                     # wall between loading hall and cell block
    d.fill(8, 5, 4, 8, 6, 5, AIR)                     # north gallery passes
    d.fill(8, 5, 15, 8, 6, 16, AIR)                   # south gallery passes
    for y in (3, 4, 5):
        for z in (6, 14):
            d.set(8, y, z, logb())
    # corridor
    d.fill(9, 2, 9, 23, 2, 11, PL)
    d.fill(9, 3, 9, 23, 6, 11, AIR)
    for x in range(9, 24):
        d.set(x, 2, 10, "stripped_spruce_wood[axis=x]")
    # corridor walls above the cell fronts (y=5..6) and the end wall (x=24)
    for x in range(9, 25):
        for z in (8, 12):
            d.set(x, 5, z, PL if x % 2 == 0 else logb())
            d.set(x, 6, z, SB if x % 2 == 0 else logb())
    for z in range(8, 13):
        for y in (5, 6):
            d.set(24, y, z, SB)
    # cell fronts: separator pillars (odd x), workstations + trading windows (even x)
    rows = (("n", 8, 7, 6, NORTH), ("s", 12, 13, 14, SOUTH))
    for (side, zf, zc, zg, stations) in rows:
        for x in range(9, 24, 2):
            d.set(x, 3, zf, logb())
            d.set(x, 4, zf, logb())
        for i, x in enumerate(CELLS_X):
            block, text = stations[i]
            d.set(x, 3, zf, block)
            d.set(x, 4, zf, AIR)                       # trading window
            d.set(x, 3, zc, AIR)                       # villager space
            d.set(x, 4, zc, AIR)
            label(d, x, 5, zf + (1 if side == "n" else -1), "south" if side == "n" else "north", text)

    # ---------------------------------------------------------------- upper level: galleries, gates, drop holes
    d.fill(9, 5, 4, 27, 6, 7, AIR)
    d.fill(9, 5, 13, 27, 6, 16, AIR)
    d.fill(25, 5, 8, 27, 6, 12, AIR)
    for (side, zf, zc, zg, stations) in rows:
        for x in range(9, 24, 2):                      # fences on the separators around the holes
            d.set(x, 5, zg, FENCE)
            d.set(x, 5, zc, FENCE)
        for x in CELLS_X:
            d.set(x, 5, zg, gate("north" if side == "n" else "south"))
    for x in (24,):
        d.set(x, 5, 7, FENCE)                          # close the plaza side of the last north / south hole
        d.set(x, 5, 13, FENCE)
    # galleries over the loading hall (north side) and the stair landing
    d.fill(2, 4, 4, 7, 4, 6, PL)
    d.fill(2, 4, 4, 8, 4, 5, PL)
    for x in range(3, 8):
        d.set(x, 5, 6, FENCE)
    d.set(8, 4, 6, SB)

    # ---------------------------------------------------------------- loading hall (west, x=2..7, walk y=2)
    d.fill(2, 2, 4, 7, 6, 16, AIR)
    d.fill(2, 4, 4, 7, 4, 6, PL)
    d.fill(2, 4, 4, 7, 4, 5, PL)
    for x in range(3, 8):
        d.set(x, 5, 6, FENCE)
    for x in range(2, 8):
        for z in range(4, 17):
            d.set(x, 1, z, "spruce_planks" if (x + z) % 2 else "smooth_stone")
    # north entrance: iron door (villagers can't open it) with a button on each side
    d.door(4, 2, Z1, facing="south", wood="iron")
    d.set(3, 3, 2, "stone_button[face=wall,facing=north,powered=false]")
    d.set(3, 3, 4, "stone_button[face=wall,facing=south,powered=false]")
    d.set(4, 4, Z1, logb("x"))
    # player stairs up to the north gallery (along x=2, climbing north)
    d.set(2, 2, 8, stair("spruce", "north"))
    d.set(2, 2, 7, PL)
    d.set(2, 3, 7, stair("spruce", "north"))
    d.set(2, 2, 6, PL)
    d.set(2, 3, 6, PL)
    d.set(2, 4, 6, stair("spruce", "north"))
    # door into the corridor: step + fence gate in the x=8 wall
    d.set(7, 2, 10, stair("stone_brick", "east"))
    d.door(8, 3, 10, facing="east", wood="iron")
    d.set(7, 4, 11, "stone_button[face=wall,facing=west,powered=false]")
    d.set(9, 4, 9, "stone_button[face=wall,facing=east,powered=false]")
    # minecart villager lift on the south side
    d.fill(5, 2, 15, 5, 3, 15, SB)
    d.fill(6, 2, 15, 6, 4, 15, SB)
    d.fill(7, 2, 15, 7, 4, 16, SB)
    d.set(6, 5, 15, FENCE)
    d.set(2, 2, 16, "powered_rail[powered=false,shape=east_west,waterlogged=false]")
    d.set(2, 3, 16, "stone_button[face=wall,facing=north,powered=false]")
    d.set(3, 2, 16, "rail[shape=east_west,waterlogged=false]")
    d.set(4, 1, 16, "redstone_block")
    d.set(4, 2, 16, "powered_rail[powered=true,shape=ascending_east,waterlogged=false]")
    d.set(5, 2, 16, "redstone_block")
    d.set(5, 3, 16, "powered_rail[powered=true,shape=ascending_east,waterlogged=false]")
    d.set(6, 2, 16, SB)
    d.set(6, 3, 16, "redstone_block")
    d.set(6, 4, 16, "powered_rail[powered=true,shape=ascending_east,waterlogged=false]")
    d.set(7, 5, 16, "powered_rail[powered=true,shape=east_west,waterlogged=false]")
    d.set(8, 4, 16, "redstone_block")
    d.set(8, 5, 16, "activator_rail[powered=true,shape=east_west,waterlogged=false]")
    d.set(9, 5, 16, "rail[shape=east_west,waterlogged=false]")
    d.set(10, 5, 16, "chiseled_stone_bricks")       # bumper: the empty cart stops here

    # ---------------------------------------------------------------- zombie curing station (east end)
    d.set(24, 3, 10, "lectern[facing=west,has_book=false,powered=false]")
    d.set(24, 4, 10, AIR)                              # trading window
    d.fill(25, 3, 10, 25, 6, 10, AIR)                 # villager space + drop hole
    d.set(25, 5, 9, FENCE)
    d.set(26, 5, 10, gate("west"))
    d.set(25, 1, 11, SB)                               # zombie cell: floor one block lower
    d.set(25, 2, 11, AIR)
    d.set(25, 3, 11, AIR)
    d.set(25, 4, 11, "iron_trapdoor[facing=south,half=top,open=true,powered=true,waterlogged=false]")
    d.set(25, 5, 11, "polished_andesite")
    d.set(25, 6, 11, FENCE)
    d.set(23, 4, 11, "lever[face=wall,facing=west,powered=true]")
    for z in range(12, 17):                            # zombie lane (roofed, lit by glowstone in its roof)
        d.set(25, 1, z, SB)
        d.set(25, 2, z, AIR)
        d.set(25, 3, z, AIR)
    d.set(25, 4, 14, "glowstone")
    d.set(25, 2, Z2, gate("south"))
    d.set(25, 3, Z2, AIR)

    # ---------------------------------------------------------------- lighting
    for x in (3, 6):
        for z in (8, 12):
            lantern(d, x, 6, z)
    for x in range(10, 24, 3):
        lantern(d, x, 6, 10)
    for x in (7, 14, 18, 22, 26):
        lantern(d, x, 6, 4)
        lantern(d, x, 6, 16)
    for z in (6, 10, 14):
        lantern(d, 27, 6, z)
    lantern(d, 7, 3, 4)

    # ---------------------------------------------------------------- roof
    d.gable(X1, Z1, X2, Z2, 8, axis="x", stairs="spruce_stairs", ridge="spruce_slab", end=PL)

    # ---------------------------------------------------------------- outside: path, controller, decoration
    d.hut(15, 1, 0)
    for x in range(4, 16):
        d.set(x, 1, 1, "gravel")
    for z in (0, 2):
        for x in (4, 5):
            d.set(x, 1, z, "gravel")
    d.set(4, 1, 1, "gravel")
    d.set(5, 1, 1, "gravel")
    for z in range(1, 20):
        d.set(29, 1, z, "gravel")
    for x in range(16, 30):
        d.set(x, 1, 1, "gravel")
    for x in range(25, 30):
        d.set(x, 1, 18, "gravel")
    for x in range(2, 8):                              # entrance awning
        d.set(x, 4, 2, "spruce_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
    d.set(2, 2, 2, "hay_block[axis=y]")
    d.set(6, 2, 2, "barrel[facing=up,open=false]")
    lantern(d, 2, 3, 2, hanging=False)
    lantern(d, 6, 3, 2, hanging=False)

    # ---------------------------------------------------------------- instructions
    board(d, 12, 3, 2, "north", [
        ["TRADING HALL", "14 trade cells", "+ zombie cure", "cell"],
        ["BRING:", "jobless", "villagers,", "1 minecart"],
        ["1. Push one in", "the cart in the", "SW corner,", "press button"],
        ["2. Upstairs:", "open the gate", "of an empty", "cell: it drops"],
        ["OUTPUT:", "trade through", "the windows in", "the corridor"]])
    label(d, 2, 3, 15, "east", ["MINECART HERE", "push villager", "in, press the", "button: lift"])
    label(d, 2, 4, 15, "east", ["VILLAGER LIFT", "drops it on", "the south", "gallery"])
    label(d, 9, 6, 16, "north", ["DROP-OFF", "villagers get", "out here, walk", "to open gates"])
    label(d, 12, 6, 4, "south", ["CELL GATES", "open the gate", "of a free cell", "close it after"])
    label(d, 12, 6, 16, "north", ["CELL GATES", "open the gate", "of a free cell", "close it after"])
    label(d, 7, 4, 9, "west", ["CORRIDOR", "trade here", "->"])
    label(d, 9, 5, 9, "south", ["JOB TIP: break", "+ replace the", "workstation to", "reroll trades"])
    label(d, 9, 4, 11, "north", ["Lock trades:", "trade once.", "No bed needed", "for trading"])
    board(d, 23, 6, 9, "west", [
        ["ZOMBIE CURE", "1. lure zombie", "in (SE gate),", "name-tag it"],
        ["2. Hard mode:", "lever OFF: it", "bites, villager", "-> zombie vill."],
        ["3. lever ON,", "splash weakness", "+ gold apple:", "cheap trades"]])
    label(d, 23, 5, 10, "west", ["CURING CELL", "librarian", "(lectern)"])
    label(d, 23, 5, 11, "west", ["LEVER", "ON = wall shut", "OFF = zombie", "can bite"])
    label(d, 24, 3, 18, "south", ["ZOMBIE IN", "lure 1 zombie", "in, close the", "gate behind it"])
    guide(d, 9, 3, 11, "north", "Trading Hall", [
        "TRADING HALL\n\n14 trade cells + a zombie curing cell. Jobs: 2 librarians, cleric, armorer, "
        "toolsmith, weaponsmith, farmer, fletcher, cartographer, mason, butcher, leatherworker, shepherd, "
        "fisherman.",
        "BRING\n- jobless villagers\n- 1 minecart\n- to cure: 1 zombie, a name tag, splash potion of "
        "weakness + golden apple\n- goods to trade\nNo beds needed: they trade and restock without one.",
        "LOADING\n1. Minecart on the rail in the SW corner. Push a villager in, press the button: the lift "
        "drops it on the south gallery.\n2. Upstairs, open the gate of ONE empty cell.",
        "3. It walks to that free workstation, drops in and takes the job. Close the gate.\nOne villager "
        "and one open gate at a time.",
        "JOBS\nThe workstation under the window sets the job (sign above). Before the first trade, break "
        "and replace it to reroll the trades. Trade once to lock them. They restock at it by day.",
        "ZOMBIE CURE\nLure a zombie in at the SE gate, name-tag it. Hard mode. Lever OFF: it bites, the "
        "villager turns. Lever ON, splash weakness + golden apple: cured, big discounts."])

    # ---------------------------------------------------------------- in-game test
    spawns = [("minecraft:villager", x, 3, 7, 1) for x in CELLS_X]
    spawns += [("minecraft:villager", x, 3, 13, 1) for x in CELLS_X]
    spawns += [("minecraft:villager", 25, 3, 10, 1)]
    d.farm_test(expect={}, spawns=spawns, ticks=3000, entities=[("minecraft:villager", 15, "employed")])
    return d
