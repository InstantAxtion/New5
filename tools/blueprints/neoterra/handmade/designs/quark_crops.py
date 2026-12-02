"""
Farmworks Quark crop farms (decorations/cropfarms/, pack "FarmworksQuark"): fully automatic plant farms that
REPLANT with Quark's "Dispensers Place Blocks" and break wood with Quark's IRON ROD.

Checked in the jars (Quark 4.1-489 / Zeta 1.1-41, decompiled; Minecraft 1.21.1 sources from NeoForge 21.1.267):
  * DispensersPlaceBlocksModule: at setup it walks EVERY block, takes block.asItem() and, if that is a BlockItem
    (ItemNameBlockItem counts) whose dispenser behaviour is still the default one, registers a placing behaviour.
    So it places: cocoa beans (block cocoa), wheat seeds (wheat), carrots (carrots), potatoes (potatoes), birch
    saplings, chorus flowers - none of them has a vanilla dispenser behaviour (bone meal keeps its own, it is not
    a BlockItem). Placing = BlockItem.place with a DirectionalPlaceContext at the cell in front of the dispenser,
    "clicked face" = the dispenser's facing. A taken cell or a failed canSurvive is a quiet failure: the item stays
    in the dispenser (OptionalDispenseItemBehavior, nothing is spat out).
      - cocoa: CocoaBlock.getStateForPlacement tries the context's getNearestLookingDirections() in order and
        takes the first HORIZONTAL one with a jungle log behind it; for a dispenser facing north the order is
        down, NORTH, east, west, up, south -> a dispenser facing a jungle log across one air cell plants the pod
        on that log.
      - crops need farmland under them and light >= 8 at the crop cell (CropBlock.canSurvive), saplings need dirt,
        a chorus flower needs end stone (or chorus plant) under it.
  * IronRodModule / Zeta's ZetaPistonStructureResolver (Quark switches the resolver on with "Pistons Move Tile
    Entities", on by default): a rod whose `facing` is the push direction is pushed one cell and the block in
    front of it is put on the piston's destroy list (dropResources, no tool) if it is pushable; a sticky piston
    pulls the rod back. Unpushable things in front (an extended piston head, a moving block, obsidian) make the
    whole push fail - nothing breaks.
  * Vanilla facts used: cocoa / crops / chorus plant / chorus flower / saplings / sugar cane are
    PushReaction.DESTROY (a piston pushing into them breaks them, a STICKY piston never pulls them); a sticky piston
    pulls a log. A chorus flower broken without an entity drops nothing (loot condition entity_properties). Sugar
    cane grows a block every 16 random ticks; that makes the TIMER of the cocoa, chorus and crop farms: an observer
    sees the cane grow, a piston cuts it, the pulse starts the harvest. Being random-tick driven, the timer runs at
    the same pace as the plants (and stops when the chunk is not loaded, like the plants).
  * Trees: TreeFeature.getMaxFreeTreeHeight needs every cell within the tree's "minimum size" to be FREE (air,
    leaves, replaceable plants or ANY LOG): for birch TwoLayersFeatureSize(1, 0, 1) = only the sapling cell on the
    sapling's level, the 3x3 column around the trunk from one block up to trunk height + 1. Anything else there
    (a rod, a piston) and the sapling never grows. The tree farm therefore keeps that column free: its pushers are
    LOGS (they count as free), its rods sit two blocks from the trunk.

Redstone conventions (Java block states): observer facing = the side it WATCHES, it pulses (2 gt) out of its back;
piston facing = push direction; repeater / comparator facing = the side the INPUT comes from (DiodeBlock reads
pos.relative(facing)), delay 4 = 8 game ticks; hopper facing = output side; dispenser facing = the side it uses its
item on. Dust powers the block under it and the block it points at, never the block above, and a block powered by
dust activates pistons / dispensers next to it but no other dust. Every dust's connection shape is computed by
autowire() below with the RedStoneWireBlock rules (the test server never re-shapes dust).

Only water SOURCE blocks are placed. Flowing water in the crop farm comes from the flush dispenser in game.
"""
from hm import Design, design, AIR
from designs.farms_plants2 import (logb, slab, stair, hopper, observer, piston, dispenser, rep, comp, chest,
                                   lantern, output, label, board, guide, roof, FENCE)

SB = "stone_bricks"
CB = "cobblestone"
SS = "smooth_stone"
PL = "spruce_planks"
GLASS = "glass"
WATER = "water[level=0]"
MUD = "mud"
OBS = "obsidian"
WIRE = "redstone_wire[east=none,north=none,power=0,south=none,west=none]"


def rod(f):
    return f"quark:iron_rod[connected=false,facing={f}]"


def sticky(f):
    return piston(f, sticky=True)


def button(f):
    return f"stone_button[face=wall,facing={f},powered=false]"


# ============================================================================================ autowire
_HDIRS = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}
_OPP = {"north": "south", "south": "north", "east": "west", "west": "east"}
_COND_END = ("stone_bricks", "cobblestone", "stone", "smooth_stone", "planks", "_log", "_wood", "obsidian", "dirt",
             "mud", "end_stone", "end_stone_bricks", "dispenser", "dropper", "barrel", "purpur_block", "bricks",
             "sand", "coarse_dirt", "terracotta", "concrete")
_SOURCES = ("comparator", "redstone_torch", "redstone_wall_torch", "lever", "button", "daylight_detector",
            "redstone_block", "target", "lectern", "trapped_chest", "pressure_plate", "tripwire_hook",
            "detector_rail")


def _nm(st):
    return st.split("[")[0].split(":")[-1]


def _prop(st, k):
    if "[" not in st:
        return None
    for kv in st.split("[")[1].rstrip("]").split(","):
        a, b = kv.split("=")
        if a == k:
            return b
    return None


def conductor(st):
    n = _nm(st)
    return n != "air" and "slab" not in n and "stairs" not in n and n.endswith(_COND_END)


def sturdy_top(st):
    n = _nm(st)
    return conductor(st) or n in ("glass", "tinted_glass", "observer", "piston", "sticky_piston", "hopper") or \
        ("slab" in n and _prop(st, "type") in ("top", "double"))


def _connects(st, d):
    """RedStoneWireBlock.shouldConnectTo(state, direction-from-dust-to-it)."""
    n = _nm(st)
    if n == "redstone_wire":
        return True
    if n == "repeater":
        return d is not None and _prop(st, "facing") in (d, _OPP[d])
    if n == "observer":
        return d is not None and _prop(st, "facing") == d
    return d is not None and any(n.endswith(s) for s in _SOURCES)


def autowire(d):
    """Give every redstone_wire the connection shape the game computes (RedStoneWireBlock.getConnectionState)."""
    def g(x, y, z):
        return d.get(x, y, z) if d.bp.inside(x, y, z) else AIR
    wires = [(x, y, z) for x, y, z, st in d.bp.blocks() if _nm(st) == "redstone_wire"]
    for (x, y, z) in wires:
        assert sturdy_top(g(x, y - 1, z)), f"dust at {(x, y, z)} has no support ({g(x, y - 1, z)})"
        open_above = not conductor(g(x, y + 1, z))
        side = {}
        for dn, (dx, dz) in _HDIRS.items():
            nb = g(x + dx, y, z + dz)
            s = "none"
            if open_above and sturdy_top(nb) and _nm(g(x + dx, y + 1, z + dz)) == "redstone_wire":
                s = "up"
            elif _connects(nb, dn) or (not conductor(nb) and _nm(g(x + dx, y - 1, z + dz)) == "redstone_wire"):
                s = "side"
            side[dn] = s
        ns = side["north"] != "none" or side["south"] != "none"
        ew = side["east"] != "none" or side["west"] != "none"
        if not ns:
            for k in ("east", "west"):
                side[k] = side[k] if side[k] != "none" else "side"
        if not ew:
            for k in ("north", "south"):
                side[k] = side[k] if side[k] != "none" else "side"
        d.set(x, y, z, f"redstone_wire[east={side['east']},north={side['north']},power=0,south={side['south']},"
                       f"west={side['west']}]")


# ============================================================================================ cane timer
def cane_timer(d, cx, b, cz, tall=1, hop="east"):
    """Sugar-cane timer: cane on MUD (cx, b, cz) with a water source east of the mud; the observer watches the cell
    `tall` + 1 blocks up the cane. Only tall=2 is used: the observer watches the 3rd block -> one pulse every
    32 random ticks of the cane (~36 min). (tall=1 - observer on the cut cell itself - oscillates: the piston head
    moving in and out of the watched cell re-triggers the observer.) The observer O (cx, cy, cz-1) faces south (watches
    the cane), its back pulses into the dust (cx, cy, cz-2); that dust runs west and down to the cutting piston
    (cx-1, b+2, cz) (facing east, cuts at the 2nd block - everything above breaks too; the bottom block stays and
    grows again). The cut cane falls on the mud (a hopper under the mud facing `hop` takes it, or it despawns).
    The 3rd block breaks one tick after the cut, while the observer is still powered: ONE pulse per cycle.
    Returns the pulse dust cell (cx, cy, cz-2): continue the trigger line from its north side."""
    cy = b + 1 + tall
    d.set(cx, b - 1, cz, hopper(hop) if hop else SB)
    d.set(cx, b, cz, MUD)
    d.set(cx + 1, b, cz, WATER)
    d.set(cx + 1, b - 1, cz, SB)
    for (x, z) in ((cx + 2, cz), (cx + 1, cz - 1), (cx + 1, cz + 1)):
        if d.air(x, b, z):
            d.set(x, b, z, SB)
    d.set(cx, b + 1, cz, "sugar_cane[age=0]")
    for y in range(b + 2, cy + 1):
        d.set(cx, y, cz, AIR)
        d.__dict__.setdefault("keep_air", set()).add((cx, y, cz))   # glass_case() must leave the cane room free
    d.set(cx, cy + 1, cz, GLASS)                         # cap: the cane never grows past the observer's cell
    d.set(cx - 1, b + 2, cz, piston("east"))
    d.set(cx - 1, b + 1, cz, SB)
    d.set(cx, cy, cz - 1, observer("south"))
    for y in range(b + 1, cy):
        d.set(cx, y, cz - 1, SB)
    d.set(cx, cy, cz - 2, WIRE)
    d.set(cx, cy - 1, cz - 2, SB)
    d.set(cx - 1, cy, cz - 2, WIRE)
    d.set(cx - 1, cy - 1, cz - 2, SB)
    if cy == b + 2:
        d.set(cx - 1, b + 2, cz - 1, WIRE)
        d.set(cx - 1, b + 1, cz - 1, SB)
    else:                                               # step down to the piston level
        d.set(cx - 1, cy, cz - 1, AIR)
        d.set(cx - 1, b + 2, cz - 1, WIRE)
        d.set(cx - 1, b + 1, cz - 1, SB)
    return (cx, cy, cz - 2)


def glass_case(d, x1, y1, z1, x2, y2, z2):
    """Fill the empty cells of a box with glass (to box in a mechanism so nobody walks into it)."""
    for x in range(x1, x2 + 1):
        for y in range(y1, y2 + 1):
            for z in range(z1, z2 + 1):
                if d.air(x, y, z) and (x, y, z) not in d.__dict__.get("keep_air", ()):
                    d.set(x, y, z, GLASS)


def walls(d, X1, Z1, X2, Z2, y1, top, wall=CB, post_step=4):
    """Outer walls (stone-brick course at y1, `wall` above up to top-1, stripped spruce posts, log beam at top)."""
    posts = {(X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2)}
    for x in range(X1 + post_step, X2 - 1, post_step):
        posts |= {(x, Z1), (x, Z2)}
    for z in range(Z1 + post_step, Z2 - 1, post_step):
        posts |= {(X1, z), (X2, z)}
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            if not (x in (X1, X2) or z in (Z1, Z2)):
                continue
            for y in range(1, top + 1):
                if y == top:
                    st = logb("x") if z in (Z1, Z2) else logb("z")
                elif (x, z) in posts:
                    st = logb() if y > 1 else SB
                else:
                    st = SB if y <= y1 else wall
                d.set(x, y, z, st)
    return posts


def lab(d, x, y, z, facing, lines):
    """A wall sign label (<= 4 lines of <= 15 characters): free cell, nothing aimed at it, a solid block behind it
    (dispensers, observers and hoppers count)."""
    from designs.farms_plants2 import _free_cell, _VEC
    assert len(lines) <= 4 and all(len(t) <= 15 for t in lines), lines
    _free_cell(d, x, y, z, "sign")
    dx, dy, dz = _VEC[facing]
    back = d.get(x - dx, y - dy, z - dz)
    assert conductor(back) or _nm(back) in ("glass", "dispenser", "observer", "hopper"), f"sign {(x, y, z)}: {back}"
    d.sign(x, y, z, facing, lines, wood="spruce")


def add_windows(d, X1, Z1, X2, Z2, ys):
    """1-wide glass-pane windows in the cobblestone wall cells midway between the posts, at heights `ys`."""
    for y in ys:
        for x in range(X1, X2 + 1):
            for z in range(Z1, Z2 + 1):
                if not (x in (X1, X2) or z in (Z1, Z2)):
                    continue
                along = (x - X1) if z in (Z1, Z2) else (z - Z1)
                if along % 4 == 2 and d.get(x, y, z) == "minecraft:cobblestone":
                    d.set(x, y, z, "glass_pane")


def front(d, door_x, Z1, cx, signs):
    """Door in the north wall, guide board right of it (read left to right, signs going west from door_x-1),
    a lantern on a fence post east of the door, controller at (cx,1,0), gravel path."""
    d.door(door_x, 2, Z1, facing="north", wood="spruce")
    for y in (2, 3):
        d.set(door_x, y, Z1 - 1, AIR)
    if d.air(door_x + 2, 2, Z1 - 1):
        d.set(door_x + 2, 2, Z1 - 1, FENCE)
        lantern(d, door_x + 2, 3, Z1 - 1, hanging=False)
    board(d, door_x - 1, 3, Z1 - 1, "north", signs)
    d.hut(cx, 1, 0)
    for z in range(1, Z1):
        d.set(door_x, 1, z, "gravel")
    for xx in range(min(door_x, cx), max(door_x, cx) + 1):
        d.set(xx, 1, 1, "gravel")


# ============================================================================================ tree farm
@design("autotrees")
def autotrees(pack, rel, L):
    """Automatic BIRCH tree farm: a dispenser plants the sapling and bone-meals it, iron rods break the logs.

    Birch: a straight 5-7 log trunk, no branches. The tree stands at T = (8, y4, 12) on dirt.
    The tree only grows while the 3x3 column round the trunk (from one block above the sapling up to trunk + 1) is
    free of everything but air, leaves and logs, so the machine works in three separate phases, driven by a hopper
    ring clock (six hoppers, ONE item in it; it spends ~8 gt in each hopper, period ~48 gt):
      phase W (comparator on hopper A, gt 0-8): levels 1-6 (y5..10): sticky piston W (6,y,12) facing east pushes
        the pusher LOG L (7,y,12) (stripped birch: logs count as free space for the tree) into the trunk cell and
        the trunk log into the empty cell (9,y,12), then pulls L back.
      phase E (hopper C, gt 16-24): sticky piston E (11,y,12) facing west pushes its iron rod R (10,y,12) into
        (9,y,12) and breaks what is there (the log, or a leaf the tree grew there); it pulls the rod back.
        Level 0: the sticky piston SP0 (10,4,12) facing west reaches into (9,4,12) and, retracting, PULLS the
        bottom log out of the sapling cell (a sticky piston never pulls a sapling - DESTROY push reaction).
      phase D (hopper E'', gt 32-40): the dispenser D (8,4,11) facing south shoots one random filled slot at the
        sapling cell: a sapling is only placed in an empty cell, bone meal only works on a sapling (45 % per meal to
        grow a stage), everything else fails quietly and costs nothing. In the same phase the rod R0 (9,4,13),
        pushed north by (9,4,14), breaks the bottom log SP0 pulled out. During phase D every piston head and
        rod is out of the tree's way, so the bone meal can grow the tree.
    If a leaf sits in (9,y,12) when W pushes (the crown grew there), the push line runs L, log, leaf, rod,
    E-piston into OBSIDIAN (12,y,12) and FAILS: nothing breaks; the next E phase clears the leaf.
    The crown leaves that do not stand in the way stay for good (they touch the pusher logs, so they never decay):
    harmless, leaves count as free space for the next tree.
    Power for the 6-high piston columns: a glass zigzag dust staircase climbs beside each column; on every second
    level a dust points into a piston and powers the stone it sits on, which powers the piston one level down.
    Logs (and the odd sapling / stick from the broken leaves) fall to the hopper floor (y3) and run to the
    OUTPUT barrel (13,2,14) in the aisle."""
    d = Design(pack, rel, size=(17, 24, 20), gy=1, paving="grass_block")
    T, Z, Y = 8, 12, 4
    X1, Z1, X2, Z2 = 1, 2, 15, 18
    top = 14
    for x in range(X1 + 1, X2):
        for z in range(Z1 + 1, Z2):
            d.set(x, 1, z, SS)
    for x in range(2, 13):
        for z in range(3, 18):
            d.set(x, 2, z, SB)
            d.set(x, 3, z, SB)
    walls(d, X1, Z1, X2, Z2, 2, top)
    add_windows(d, X1, Z1, X2, Z2, (6, 7, 10, 11))
    # ---------------------------------------------------------------- level 0
    d.set(T, Y - 1, Z, "dirt")
    d.set(T, Y, Z - 1, dispenser("south"))                                   # D: saplings + bone meal
    d.set(T + 2, Y, Z, sticky("west"))                                       # SP0 (pulls the bottom log east)
    d.set(T + 1, Y, Z + 1, rod("north"))                                     # R0
    d.set(T + 1, Y, Z + 2, sticky("north"))                                  # RP0
    # ---------------------------------------------------------------- levels 1..6
    for k in range(1, 7):
        y = Y + k
        d.set(T - 2, y, Z, sticky("east"))                                   # W
        d.set(T - 1, y, Z, "stripped_birch_log[axis=x]")                     # L (pusher log)
        d.set(T + 2, y, Z, rod("west"))                                      # R
        d.set(T + 3, y, Z, sticky("west"))                                   # E
        d.set(T + 4, y, Z, OBS)                                              # failsafe
    # W bus (x T-3 feeders, T-4 / T-5 zigzag, z = Z)
    for k in (2, 4, 6):
        d.set(T - 3, Y + k, Z, WIRE)
        d.set(T - 3, Y + k - 1, Z, SB)
    for (x, y) in [(T - 5, Y + 1), (T - 4, Y + 2), (T - 5, Y + 3), (T - 4, Y + 4), (T - 5, Y + 5), (T - 4, Y + 6)]:
        d.set(x, y, Z, WIRE)
        d.set(x, y - 1, Z, GLASS)
    # E bus (z Z-1 feeders, Z-2 / Z-3 zigzag, x = T+3)
    for k in (2, 4, 6):
        d.set(T + 3, Y + k, Z - 1, WIRE)
        d.set(T + 3, Y + k - 1, Z - 1, SB)
    for (z, y) in [(Z - 3, Y + 1), (Z - 2, Y + 2), (Z - 3, Y + 3), (Z - 2, Y + 4), (Z - 3, Y + 5), (Z - 2, Y + 6)]:
        d.set(T + 3, y, z, WIRE)
        d.set(T + 3, y - 1, z, GLASS)
    # ---------------------------------------------------------------- clock: six hoppers in a ring (y4)
    ring = {(5, 4): "east", (6, 4): "east", (7, 4): "south", (7, 5): "west", (6, 5): "west", (5, 5): "north"}
    for (x, z), f in ring.items():
        d.set(x, Y, z, hopper(f))
        d.set(x, Y + 1, z, SB)                       # full blocks on top: the ring never sucks up stray items
    d.set(4, Y, 4, comp("east"))                     # CA reads A (5,4,4)      -> phase W
    d.set(3, Y, 4, rep("east", 1))
    d.set(8, Y, 4, comp("west"))                     # CC reads C (7,4,4)      -> phase E
    d.set(9, Y, 4, rep("west", 1))
    d.set(6, Y, 6, comp("north"))                    # CE reads E'' (6,4,5)    -> phase D
    d.set(6, Y, 7, rep("north", 1))
    # phase W: x=2 down to z11, east and up into the W bus foot (3,5,12)
    for z in range(4, 12):
        d.set(2, Y, z, WIRE)
    d.set(2, Y, 7, rep("north", 1))
    d.set(3, Y, 11, WIRE)
    # phase E: east along z4, down x=12 to z12, west into SP0; branch (11,4,8) up into the E bus foot (11,5,9)
    for x in (10, 11, 12):
        d.set(x, Y, 4, WIRE)
    for z in range(5, 13):
        d.set(12, Y, z, WIRE)
    d.set(12, Y, 6, rep("north", 1))                 # signal boost
    d.set(11, Y, 12, WIRE)
    d.set(11, Y, 8, WIRE)
    # phase D: (6,4,8) -> east to x8, south into D (8,4,11); west column x6 south to z14, east into RP0 (9,4,14)
    d.set(6, Y, 8, WIRE)
    d.set(7, Y, 8, WIRE)
    for z in (8, 9, 10):
        d.set(8, Y, z, WIRE)
    for z in range(9, 15):
        d.set(6, Y, z, WIRE)
    d.set(7, Y, 14, WIRE)
    d.set(8, Y, 14, WIRE)
    # ---------------------------------------------------------------- hopper floor (y3) and output
    hop = {(9, 11): "south", (9, 12): "south", (9, 13): "south", (9, 14): "east", (10, 11): "south",
           (10, 12): "south", (10, 13): "south", (10, 14): "east", (8, 13): "east", (11, 14): "east",
           (12, 14): "down"}
    for (x, z), f in hop.items():
        d.set(x, Y - 1, z, hopper(f))
    d.set(12, 2, 14, hopper("east"))
    output(d, 13, 2, 14)
    for (x, y, z, st) in d.bp.blocks():
        pass
    for x in range(2, 13):                          # dust supports next to hoppers: glass (no hopper lock)
        for z in range(4, 17):
            if "redstone_wire" in d.get(x, Y, z) and d.get(x, Y - 1, z) == "minecraft:stone_bricks":
                d.set(x, Y - 1, z, GLASS)
    # ---------------------------------------------------------------- catwalks (standing y4) and stairs
    # north catwalk z3 (to the clock hopper A), south catwalk z16 (to the dispenser over (8,4,15))
    for (y, z) in ((2, 7), (3, 6)):
        d.set(13, y, z, stair("spruce", "north"))
    d.set(13, 2, 6, PL)
    for z in (3, 4, 5):
        d.set(13, 2, z, PL)
        d.set(13, 3, z, PL)
    for (y, z) in ((2, 15), (3, 16)):
        d.set(13, y, z, stair("spruce", "south"))
    d.set(13, 2, 16, PL)
    d.set(13, 2, 17, PL)
    d.set(13, 3, 17, PL)
    # ---------------------------------------------------------------- light
    for (x, z) in ((2, 3), (12, 3), (13, 4), (2, 17), (12, 17), (13, 17), (3, 15), (11, 16), (4, 9), (10, 7)):
        if d.air(x, Y, z) and not d.air(x, Y - 1, z):
            lantern(d, x, Y, z, hanging=False)
    for (x, z) in ((14, 5), (14, 10), (14, 15)):
        lantern(d, x, top - 1, z)
    roof(d, X1, Z1, X2, Z2, top + 1, axis="z")
    autowire(d)
    front(d, 14, Z1, 8, [
        ["BIRCH TREE", "FARM - QUARK", "Automatic", "Makes: logs"],
        ["BRING: birch", "saplings, bone", "meal (lots), 1", "cobblestone"],
        ["SETUP: 1. Put", "saplings + bone", "meal in the", "dispenser"],
        ["2. Put 1 cobble", "in the clock", "hopper (north", "catwalk)"],
        ["OUTPUT:", "barrel in the", "aisle. Needs", "QUARK mod"]])
    lab(d, 5, 5, 3, "south", ["CLOCK: put 1", "cobblestone in", "the hopper in", "front, low"])
    lab(d, T + 1, Y, Z - 1, "east", ["INPUT: birch", "saplings AND", "bone meal in", "this dispenser"])
    lab(d, 14, 3, 13, "west", ["OUTPUT: logs", "+ saplings in", "the barrel by", "the stairs"])
    guide(d, 14, 2, 9, "west", "Birch Tree Farm", [
        "BIRCH TREE FARM\nNeeds the QUARK mod (dispensers place blocks, iron rods).\nFully automatic: plants, "
        "grows and chops birch trees. About 5-6 logs a tree, a tree every ~20 s while there is bone meal.",
        "BRING\n- birch saplings\n- bone meal, ~6 per tree (lots)\n- 1 cobblestone\nSETUP\n1. South catwalk: "
        "fill the dispenser with saplings and bone meal, mixed.",
        "2. North catwalk: put ONE cobblestone in the clock hopper. Just one!\nThat's all. Logs go to the barrel "
        "in the aisle by the south stairs.",
        "HOW IT WORKS\nThe clock item runs round 6 hoppers. Phase 1: pistons push the trunk one block east with "
        "pusher logs. Phase 2: iron rods break it. Phase 3: the dispenser plants and bone-meals.",
        "WHY LOGS?\nA birch only grows if the space round its trunk is free (air, leaves or logs). So the pushers "
        "are logs and the rods wait 2 blocks away. Old leaves stay - that's fine.",
        "TIPS\n- Never more than 1 item in the clock.\n- Put nothing next to the trunk.\n- No saplings or bone "
        "meal: it just waits.\n- Keep the chunk loaded."])
    d.farm_test(expect={"minecraft:birch_log": 15},
                inputs={(5, Y, 4): [("minecraft:cobblestone", 1)],
                        (T, Y, Z - 1): [("minecraft:birch_sapling", 16), ("minecraft:bone_meal", 64),
                                        ("minecraft:bone_meal", 64), ("minecraft:bone_meal", 64)]},
                ticks=5000)
    return d


# ============================================================================================ cocoa farm
@design("autococoa")
def autococoa(pack, rel, L):
    """Fully automatic cocoa farm: pistons pick the pods, Quark dispensers plant new ones, a sugar-cane timer runs it.

    Jungle-log row (6..12, 3, 9); pods on its north face (z8, facing south) and south face (z10, facing north),
    14 pods. Per pod: a piston above it (y4, facing down: cocoa is DESTROY, the pod breaks and drops 3 beans when
    ripe, 1 when not), a hopper under it (y2), and a dispenser across the pod cell facing the log (z7 facing south,
    z11 facing north) holding cocoa beans - Quark's placing behaviour puts the pod on the log (CocoaBlock picks the
    first horizontal looking-direction with a jungle log behind; for a dispenser that is its own facing).
    Harvest line H: dust on the stones over the log row (x,5,9); each stone (x,4,9) powers the two pistons beside it.
    Replant line R: dust on the stones behind the dispensers (x,4,6) / (x,4,12), joined round the east end (x13).
    Timer: sugar cane on mud at (3,2,14), observer at its 3rd block (one pulse per 32 random ticks of the cane,
    ~36 minutes - a pod needs 2 growth steps at 1/5 per random tick, so nearly all pods are ripe by then; an
    unripe pod still gives the bean back that replants it). Pulse -> repeater (8 gt) -> H (pistons pick) ->
    2 more repeaters (16 gt later) -> R (dispensers plant on the now empty logs).
    The PRESS button (14,3,12) fires R by hand: plants the first pods right after the build (and refills gaps).
    Beans: hoppers (y2) -> collector x13 -> OUTPUT barrel (14,2,10). Refill the dispensers from it."""
    d = Design(pack, rel, size=(19, 16, 17), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 17, 15, 7
    for x in range(X1 + 1, X2):
        for z in range(Z1 + 1, Z2):
            d.set(x, 1, z, SS)
    walls(d, X1, Z1, X2, Z2, 2, top)
    add_windows(d, X1, Z1, X2, Z2, (4, 5))
    xs = range(6, 13)
    Z = 9
    # machine bed (y2) x4..13, z5..13
    for x in range(4, 14):
        for z in range(5, 14):
            d.set(x, 2, z, SB)
    for x in xs:
        d.set(x, 3, Z, "jungle_log[axis=y]")
        d.set(x, 4, Z, SB)                                   # H stone
        d.set(x, 5, Z, WIRE)                                 # H dust
        for (pz, dz, back, f) in ((Z - 1, Z - 2, Z - 3, "south"), (Z + 1, Z + 2, Z + 3, "north")):
            d.set(x, 2, pz, hopper("east"))
            d.set(x, 4, pz, piston("down"))
            d.set(x, 3, dz, dispenser(f))
            d.set(x, 4, dz, GLASS)
            d.set(x, 3, back, SB)                            # R stone
            d.set(x, 4, back, WIRE)                          # R dust
    # end walls of the machine (glass), H feed from the west, stone stop at the east end of H
    for x in (5, 13):
        for z in range(Z - 2, Z + 3):
            for y in (3, 4):
                d.set(x, y, z, GLASS)
        d.set(x, 5, Z - 1, GLASS)
        d.set(x, 5, Z + 1, GLASS)
    d.set(5, 4, Z, SB)
    d.set(5, 5, Z, WIRE)
    d.set(4, 4, Z, SB)
    d.set(4, 5, Z, WIRE)
    d.set(13, 5, Z, SB)
    # R: row z6 from the west, column x13 (on glass: the hoppers under it stay unlocked), row z12
    for x in range(3, 14):
        d.set(x, 4, Z - 3, WIRE)
        d.set(x, 3, Z - 3, SB)
    for z in range(Z - 3, Z + 4):
        d.set(13, 4, z, WIRE)
        d.set(13, 3, z, GLASS if Z - 2 <= z <= Z + 2 else SB)
    d.set(13, 4, Z + 3, WIRE)
    d.set(13, 4, Z - 1, rep("north", 1))                     # signal boost for the south row
    # collector and output
    d.set(13, 2, Z - 1, hopper("south"))
    d.set(13, 2, Z, hopper("south"))
    d.set(13, 2, Z + 1, hopper("east"))
    output(d, 14, 2, Z + 1)
    # timer (west) and the trigger line: (3,4,12) -> (3,4,11) -> rep (3,4,10) -> H node (3,4,9) -> up (4,5,9)
    #                                    H node -> rep (3,4,8) -> rep (3,4,7) -> R row start (3,4,6)
    p = cane_timer(d, 3, 2, 14, tall=2, hop=None)
    d.set(3, 4, 11, WIRE)
    d.set(3, 4, 10, rep("south", 4))
    d.set(3, 4, 9, WIRE)
    d.set(3, 4, 8, rep("south", 4))
    d.set(3, 4, 7, rep("south", 4))
    for z in range(6, 12):
        if d.air(3, 3, z):
            d.set(3, 3, z, SB)
    glass_case(d, 2, 3, 12, 4, 5, 15 - 1)
    d.set(3, 6, 13, GLASS)
    # PRESS button (plant now) on the R stone at the east end of row z12
    d.set(14, 3, Z + 3, button("east"))
    # aisle (x14..16), light, furniture
    for (x, z) in ((16, 13), (16, 12)):
        d.set(x, 2, z, chest("west") if z == 13 else "composter[level=0]")
    for x in (4, 9, 14):
        lantern(d, x, top - 1, Z)
        d.set(x, top, Z, logb("z")) if d.air(x, top, Z) else None
    for x in range(X1 + 1, X2):
        if d.air(x, top, Z):
            d.set(x, top, Z, logb("x"))
    roof(d, X1, Z1, X2, Z2, top + 1, axis="x")
    autowire(d)
    front(d, 15, Z1, 9, [
        ["COCOA FARM", "QUARK - fully", "automatic", "Makes: cocoa"],
        ["BRING: cocoa", "beans, 16 for", "each of the 14", "dispensers"],
        ["SETUP: 1. Fill", "all dispensers", "with beans", "2. PRESS button"],
        ["It picks + re-", "plants itself", "every ~36 min", "(cane timer)"],
        ["OUTPUT: barrel", "in the aisle.", "Needs QUARK", "mod installed"]])
    label(d, 14, 3, Z + 2, "east", ["PRESS: plant", "now (first", "time, or to", "refill gaps)"])
    lab(d, 14, 3, Z - 1, "east", ["INPUT: cocoa", "beans in all", "14 dispensers", "(2 rows)"])
    lab(d, 14, 3, Z + 1, "east", ["OUTPUT", "cocoa beans in", "the barrel", "below me"])
    lab(d, 2, 3, 11, "north", ["TIMER: sugar", "cane + observer", "start every", "harvest"])
    guide(d, 16, 2, 5, "west", "Cocoa Farm", [
        "COCOA FARM\nNeeds QUARK (dispensers plant cocoa beans).\nFully automatic: 14 pods on jungle logs are "
        "picked and replanted about every 36 minutes. ~40 beans a harvest.",
        "BRING\n16+ cocoa beans for each of the 14 dispensers (2 rows by the logs).\nSETUP\n1. Fill all "
        "dispensers.\n2. Press the button in the aisle once: it plants all pods now.",
        "HOW IT WORKS\nA sugar cane in the west corner is the timer: when it grows, an observer fires the pistons "
        "above the pods and they break. A moment later the dispensers plant new pods.",
        "Beans fall into the hoppers under the pods and run to the OUTPUT barrel in the aisle.\nEach replant uses "
        "1 bean from its dispenser: refill them from the barrel now and then.",
        "TIPS\n- An unripe pod still gives its bean back: nothing is lost.\n- Don't break the cane, mud or water "
        "in the timer corner.\n- The timer only runs while the chunk is loaded."])
    d.farm_test(expect={"minecraft:cocoa_beans": 30},
                inputs={(x, 3, z): [("minecraft:cocoa_beans", 16)] for x in xs for z in (Z - 2, Z + 2)},
                presses=[(14, 3, Z + 3)], ticks=12000)
    return d


# ============================================================================================ chorus farm
@design("autochorus")
def autochorus(pack, rel, L):
    """Fully automatic chorus fruit farm for THE END: a piston cuts each plant at its base, a Quark dispenser plants a
    new chorus flower, a sugar-cane timer decides when.

    Two glass shafts (interiors x2..6 / x8..12, z7..11, up to y17). A plant in a 5x5 shaft stays in the middle 3x3
    columns (a branch needs all its other neighbours empty). Per shaft (centre cx = 4 / 10, cz = 9):
      * END STONE (cx,3,9) with the chorus flower on it (the builder places the first flower);
      * piston P (cx,4,8) facing south: it breaks the base block (chorus is DESTROY); the rest of the plant loses
        its support and falls apart on the next ticks, every chorus-plant block drops 0-1 chorus fruit (the flowers
        drop nothing - their loot needs an entity);
      * dispenser D (cx-1,4,9) facing east, full of chorus flowers: Quark's placing behaviour puts a new flower on
        the end stone (a flower needs end stone under it);
      * both are fired by observers under them (facing down) that watch the redstone line in the cellar (y2):
        P's observer watches the dust (cx,2,8), D's observer watches the last repeater (cx-1,2,9) of a 3-repeater
        delay loop (24 gt): P cuts first, the plant has fallen apart, then D plants;
      * hoppers in the floor (y3) round the base take the fruit -> collector row z13 -> OUTPUT barrel (14,3,13).
      * flowers for D come in through the gallery hopper (cx-2,4,5) and a hopper line into D's back.
    Timer: sugar cane on mud (4,1,15) under the south gallery, observer at its 3rd block: one pulse per 32 random
    ticks of the cane (~36 minutes; random ticks drive the chorus as well, so the timer keeps pace with the plants:
    a chorus flower grows at most one step per random tick and a plant is fully grown - all flowers dead - after
    roughly 10-15 steps). The pulse runs west and down into the cellar, through a repeater (8 gt) up the line x6 into the bus (z4) and to
    both shafts."""
    d = Design(pack, rel, size=(20, 20, 18), gy=1, paving="end_stone")
    X1, Z1, X2, Z2, top = 1, 2, 18, 16, 6
    ES, ESB = "end_stone", "end_stone_bricks"
    for x in range(X1 + 1, X2):
        for z in range(Z1 + 1, Z2):
            d.set(x, 1, z, ESB)
    walls(d, X1, Z1, X2, Z2, 2, top)
    for (x, z) in ((X2, 6), (X2, 10), (X2, 14), (16, Z2)):
        for y in (3, 4):
            if "cobblestone" in d.get(x, y, z):
                d.set(x, y, z, "glass_pane")
    # cellar (y2) and floor (y3) over x2..13, z3..15
    for x in range(2, 14):
        for z in range(3, 16):
            d.set(x, 2, z, SB)
            d.set(x, 3, z, ESB if 6 <= z <= 12 else GLASS)
    # shafts: glass walls x1/7/13, z6/12 from y3 (y7 on the outer wall) to y17, glass roof y18
    for x in range(1, 14):
        for z in range(6, 13):
            wall = x in (1, 7, 13) or z in (6, 12)
            if wall:
                for y in range(3 if x != 1 else top + 1, 18):
                    d.set(x, y, z, GLASS)
            d.set(x, 18, z, GLASS)
    for x in (1, 7, 13):
        for z in (6, 12):
            for y in range(top + 1, 18):
                d.set(x, y, z, logb())
    shafts = (4, 10)
    cz = 9
    for cx in shafts:
        d.set(cx, 3, cz, ES)
        d.set(cx, 4, cz, "chorus_flower[age=0]")
        d.set(cx, 4, cz - 1, piston("south"))                          # P
        d.set(cx, 3, cz - 1, observer("down"))
        d.set(cx - 1, 4, cz, dispenser("east"))                        # D
        d.set(cx - 1, 3, cz, observer("down"))
        # cellar: T node, P's dust, the 3-repeater delay loop to D's observer
        d.set(cx, 2, cz - 2, WIRE)
        d.set(cx, 2, cz - 1, WIRE)
        d.set(cx, 2, cz, GLASS)
        d.set(cx - 1, 2, cz - 2, rep("east", 4))
        d.set(cx - 2, 2, cz - 2, WIRE)
        d.set(cx - 2, 2, cz - 1, rep("north", 4))
        d.set(cx - 2, 2, cz, WIRE)
        d.set(cx - 1, 2, cz, rep("west", 4))
        d.set(cx, 2, cz - 3, WIRE)                                     # under the north wall
        d.set(cx, 2, cz - 4, rep("north", 1))                          # signal boost
        # floor hoppers round the base -> south through the wall
        for (x, z, f) in ((cx + 1, cz - 1, "south"), (cx + 1, cz, "south"), (cx + 1, cz + 1, "south"),
                          (cx - 1, cz + 1, "east"), (cx, cz + 1, "east"), (cx + 1, cz + 2, "south"),
                          (cx + 1, cz + 3, "south")):
            d.set(x, 3, z, hopper(f))
        # flower feed: gallery hopper (cx-2,4,5) -> south -> east into D; glass lids keep fruit out
        for z in range(5, cz):
            d.set(cx - 2, 4, z, hopper("south"))
            d.set(cx - 2, 5, z, GLASS)
        d.set(cx - 2, 4, cz, hopper("east"))
        d.set(cx - 2, 5, cz, GLASS)
        d.set(cx - 2, 5, 5, AIR)
    # bus (y2, z4) under the gallery
    for x in range(4, 11):
        d.set(x, 2, 4, WIRE)
    # collector row z13 (y3) -> barrel (14,3,13) in the aisle
    for x in range(5, 14):
        d.set(x, 3, 13, hopper("east"))
    d.set(14, 2, 13, SB)
    output(d, 14, 3, 13)
    # timer under the south gallery; trigger: pulse net -> (2,2,14) -> z13 east (y2) -> rep (6,2,12) -> x6 north
    cane_timer(d, 4, 1, 15, tall=2, hop=None)
    for (x, z) in ((2, 14), (2, 13), (3, 13), (4, 13), (5, 13)):
        d.set(x, 2, z, WIRE)
    d.set(6, 2, 13, WIRE)
    d.set(6, 2, 12, rep("south", 4))
    for z in range(5, 12):
        d.set(6, 2, z, WIRE)
    glass_case(d, 2, 3, 13, 5, 4, 15)
    d.set(5, 3, 13, hopper("east"))
    # galleries: glass floor y3 over the strips (standing y4); stairs from the aisle to the north gallery
    for (y, z) in ((2, 7), (3, 6)):
        d.set(15, y, z, stair("spruce", "north"))
    d.set(15, 2, 6, PL)
    for x in (14, 15):
        for z in (3, 4, 5):
            d.set(x, 2, z, PL)
            d.set(x, 3, z, PL)
    # flat roofs: low roof y7 over aisle and galleries
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            if d.air(x, top + 1, z) and not (1 <= x <= 13 and 6 <= z <= 12):
                d.set(x, top + 1, z, slab("spruce"))
    for (x, z) in ((16, 5), (16, 10), (16, 14), (4, 3), (10, 3), (9, 14)):
        lantern(d, x, top - 1 if x == 16 else top, z)
    for cx in shafts:
        for (dx, dz) in ((-2, -2), (2, 2)):
            lantern(d, cx + dx, 17, cz + dz)
    autowire(d)
    front(d, 16, Z1, 10, [
        ["CHORUS FARM", "QUARK - fully", "automatic.", "Build: THE END"],
        ["BRING: chorus", "flowers: 2 for", "the builder +", "a stack to feed"],
        ["SETUP: put the", "flowers in the", "2 hoppers on", "the gallery"],
        ["It cuts and", "replants alone", "every ~36 min", "(cane timer)"],
        ["OUTPUT: barrel", "at the end of", "the aisle.", "Needs QUARK mod"]])
    lab(d, 2, 4, 4, "north", ["INPUT: chorus", "flowers into", "this hopper", "(west shaft)"])
    lab(d, 8, 4, 4, "north", ["INPUT: chorus", "flowers into", "this hopper", "(east shaft)"])
    lab(d, 14, 3, 12, "east", ["OUTPUT: chorus", "fruit in the", "barrel next to", "me (south)"])
    guide(d, 17, 2, 8, "west", "Chorus Farm", [
        "CHORUS FARM\nBuild in THE END. Needs QUARK (dispensers plant chorus flowers).\nFully automatic: 2 chorus "
        "plants are cut and replanted about every 36 minutes.",
        "BRING\n- 2 chorus flowers for the builder\n- a stack of chorus flowers\nSETUP\nUp the stairs to the "
        "gallery: put the flowers into the 2 hoppers there. They run to the dispensers.",
        "HOW IT WORKS\nA sugar cane timer under the south gallery fires a piston that breaks each plant's base: "
        "the plant falls apart into chorus fruit. Then the dispenser plants a new flower.",
        "Fruit falls on the hoppers round the base and runs to the OUTPUT barrel at the end of the aisle.\nEach "
        "cut uses 1 flower: a flower broken by a piston drops nothing.",
        "TIPS\n- Get flowers by breaking wild chorus flowers in the End by hand.\n- Keep the 5x5 glass shafts "
        "empty.\n- The timer only runs while the chunk is loaded."])
    d.farm_test(expect={"minecraft:chorus_fruit": 4},
                inputs={(cx - 1, 4, cz): [("minecraft:chorus_flower", 8)] for cx in shafts},
                ticks=9000, dimension="end")
    return d


# ============================================================================================ crop farm
@design("autocrops")
def autocrops(pack, rel, L):
    """Fully automatic wheat / carrot / potato farm: a water flush picks everything, Quark dispensers replant every
    crop, a sugar-cane timer runs it (no bone meal needed).

    Two fields, each two crop rows of 6 on farmland (x4..9): field 1 rows z5 (wheat) / z6 (carrots), field 2 rows
    z9 (potatoes) / z10 (wheat); different crops in neighbouring rows grow fastest. Every crop has a dispenser on the
    row's outer side (z4 / z7 / z8 / z11, facing the crop) with seeds / carrots / potatoes: Quark's placing
    behaviour plants on empty farmland (needs light >= 8 there: four lanterns under the ceiling).
    Water: hydration sources at farmland level (3,2,6), (10,2,5..6), (3,2,10), (10,2,9..10), each under a stone
    block, keep every farmland block within 4 of water. Flush: the water dispenser W (2,3,5) / (2,3,9) facing east holds ONE water bucket; on
    the first pulse it pours a source into the gate cell (3,3,z) and the water runs east over both rows (no water
    cell may lie under the flush path - flowing water heads for such a hole - so the hydration sources sit under
    stone) and breaks every crop (crops cannot hold water); 64 gt later the second pulse
    scoops the source up again and the flow drains. Items land on the farmland / in the end water and the hoppers
    under them (y1) carry them to the collector x11 -> OUTPUT barrel in the aisle floor (11,1,3).
    Timer: sugar cane on mud (3,1,17), observer at its 3rd block: one pulse per 32 random ticks of the cane (~36 min;
    a crop needs 7 growth steps at ~1/4 per random tick, so most are ripe by then; an unripe crop drops its seed /
    carrot / potato, which is what replants it). The pulse P: repeater A -> flush net F (pour, gt 8);
    8 repeaters along z15 -> F again (scoop, gt 72); 8 more repeaters (z15 -> x15) -> replant net R (gt ~140,
    the water is gone by then). The PRESS button (10,3,3) fires R by hand: plants the first crops."""
    d = Design(pack, rel, size=(18, 20, 20), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 16, 18, 7
    for x in range(X1 + 1, X2):
        for z in range(Z1 + 1, Z2):
            d.set(x, 1, z, SS)
    walls(d, X1, Z1, X2, Z2, 2, top)
    add_windows(d, X1, Z1, X2, Z2, (5, 6))
    # machine bed: y2 over the fields, y2..3 platform for the east and south machinery
    for x in range(2, 16):
        for z in range(4, 18):
            d.set(x, 2, z, SB)
            if x >= 11 or z >= 12:
                d.set(x, 3, z, SB)
    xs = range(4, 10)
    fields = ((5, 6, 4, 7, "minecraft:wheat_seeds", "minecraft:carrot"),
              (9, 10, 8, 11, "minecraft:potato", "minecraft:wheat_seeds"))
    for (ra, rb, za, zb, _ia, _ib) in fields:
        for z in (ra, rb):
            for x in xs:
                d.set(x, 2, z, "farmland[moisture=7]")
            for x in range(3, 11):
                d.set(x, 1, z, hopper("east"))
        d.set(3, 2, ra, SB)                              # under the gate cell
        # hydration water at farmland level, every source UNDER A SOLID BLOCK: a water cell under the flush path
        # would be a "hole" the flush water runs into instead of spreading over the rows
        for (x, z) in ((3, rb), (10, ra), (10, rb)):
            d.set(x, 2, z, WATER)
            d.set(x, 3, z, SB)
        for x in xs:
            d.set(x, 3, za, dispenser("south"))
            d.set(x, 3, zb, dispenser("north"))
            d.set(x, 4, za, WIRE)
            d.set(x, 4, zb, WIRE)
        d.set(2, 3, ra, dispenser("east"))              # W: one water bucket
        for z in (za, rb, zb):
            d.set(2, 3, z, SB)
        for z in (za, zb):
            d.set(3, 3, z, SB)
        for z in range(za, zb + 1):                      # R column at the east end
            d.set(10, 3, z, SB)
            d.set(10, 4, z, WIRE)
    # collector x11 (y1) -> barrel in the aisle floor
    for z in range(4, 11):
        d.set(11, 1, z, hopper("north"))
    output(d, 11, 1, 3)
    # flush net F: x2, on the W dispensers and blocks, down to z13
    for z in range(5, 14):
        d.set(2, 4, z, WIRE)
        if d.air(2, 3, z):
            d.set(2, 3, z, SB)
    # timer (south-west) and the delay lines on the south platform (dust y4 on y3)
    cane_timer(d, 3, 1, 17, tall=2, hop=None)
    d.set(2, 4, 14, rep("south", 4))                    # A: P (2,4,15) -> F (gt 8)
    for x in range(4, 12):
        d.set(x, 4, 15, rep("west", 4))                  # C: 8 x 8 gt
    d.set(12, 4, 15, WIRE)                               # N2
    d.set(12, 4, 14, WIRE)
    for x in range(4, 13):
        d.set(x, 4, 13, WIRE)                            # back west to F (scoop, gt 72)
    d.set(3, 4, 13, rep("east", 1))
    d.set(13, 4, 15, rep("west", 4))                     # R delay: 2 + 6 repeaters
    d.set(14, 4, 15, rep("west", 4))
    d.set(15, 4, 15, WIRE)
    for z in range(9, 15):
        d.set(15, 4, z, rep("south", 4))
    for x in range(11, 16):
        d.set(x, 4, 8, WIRE)                             # into the R net at (10,4,8)
    d.set(11, 4, 8, rep("east", 1))                      # signal boost
    # PRESS button: plant now (powers the block under the R dust at the north-east corner)
    d.set(10, 3, 3, button("north"))
    # ceiling over the fields with four hanging lanterns (light >= 10 on every crop)
    for x in range(2, 11):
        for z in range(4, 12):
            d.set(x, top, z, PL)
    for (x, z) in ((5, 5), (8, 6), (5, 9), (8, 10)):
        lantern(d, x, top - 1, z)
    for (x, z) in ((14, 10), (8, 16), (14, 17)):
        lantern(d, x, 4, z, hanging=False)
    for x in (4, 12):
        d.set(x, top, 3, PL)
        lantern(d, x, top - 1, 3)
    roof(d, X1, Z1, X2, Z2, top + 1, axis="x")
    autowire(d)
    front(d, 13, Z1, 8, [
        ["CROP FARM", "QUARK - fully", "automatic", "wheat/carrot/"],
        ["...potato.", "BRING: 1 water", "bucket per", "flush dispenser"],
        ["+ 16 seeds,", "carrots, pota-", "toes for each", "row dispenser"],
        ["SETUP: fill all", "dispensers,", "then PRESS the", "button: plants"],
        ["OUTPUT: barrel", "in the floor.", "~36 min cycle.", "Needs QUARK mod"]])
    lab(d, 9, 3, 3, "north", ["PRESS: plant", "now (button", "on the left)"])
    lab(d, 4, 3, 3, "north", ["INPUT rows N-S", "1 wheat seeds", "2 carrots", "3 potatoes"])
    lab(d, 6, 3, 3, "north", ["4 wheat seeds", "16+ in each", "dispenser of", "the row"])
    lab(d, 2, 3, 3, "north", ["FLUSH: 1 water", "bucket in each", "of the 2 west", "dispensers"])
    lab(d, 11, 3, 3, "south", ["OUTPUT: barrel", "in the floor", "below me"])
    guide(d, 15, 2, 3, "west", "Crop Farm", [
        "CROP FARM\nNeeds QUARK (dispensers plant seeds, carrots, potatoes).\nFully automatic: 24 crops, picked "
        "by a water flush and replanted about every 36 minutes.",
        "BRING\n- 2 water buckets\n- 16+ wheat seeds, carrots or potatoes for each row dispenser\nSETUP\n1. A "
        "water bucket in each of the 2 west dispensers.",
        "2. Fill the rows, north to south: wheat seeds, carrots, potatoes, wheat seeds (stand on the platform "
        "for the middle rows).\n3. Press the button in the aisle: all is planted.",
        "HOW IT WORKS\nA sugar cane in the south-west corner is the timer. When it grows tall, the west "
        "dispensers pour water over the rows (it breaks the crops) and scoop it up again.",
        "Then the row dispensers plant again. Hoppers under the farmland carry everything to the OUTPUT barrel "
        "in the aisle floor. Refill the dispensers from it. No bone meal needed.",
        "TIPS\n- Don't break the hidden water under the stone blocks: it keeps the farmland wet.\n- Keep the "
        "lanterns: crops need light.\n- The chunk must be loaded."])
    inputs = {}
    for (ra, rb, za, zb, ia, ib) in fields:
        for x in xs:
            inputs[(x, 3, za)] = [(ia, 16)]
            inputs[(x, 3, zb)] = [(ib, 16)]
        inputs[(2, 3, ra)] = [("minecraft:water_bucket", 1)]
    d.farm_test(expect={"minecraft:wheat": 6, "minecraft:carrot": 10, "minecraft:potato": 10},
                inputs=inputs, presses=[(10, 3, 3)], ticks=14000)
    return d
