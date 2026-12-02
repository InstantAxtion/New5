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
    `tall` + 1 blocks up the cane (tall=1: the 2nd block -> one pulse every 16 random ticks of the cane, ~18 min;
    tall=2: the 3rd block -> every 32 random ticks, ~36 min). The observer O (cx, cy, cz-1) faces south (watches
    the cane), its back pulses into the dust (cx, cy, cz-2); that dust runs west and down to the cutting piston
    (cx-1, b+2, cz) (facing east, cuts at the 2nd block - everything above breaks too; the bottom block stays and
    grows again). The cut cane falls on the mud (a hopper under the mud facing `hop` takes it, or it despawns).
    When the piston cuts, the observer is still powered from its own pulse, so it gives ONE pulse per cycle.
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
                if d.air(x, y, z):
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

    Birch: a straight 5-7 log trunk, no branches. One tree at T = (8, y4, 10) on dirt.
    Level 0 (y4, the sapling's level - here the tree allows neighbours):
      * dispenser D (7,4,10) facing east holds birch saplings AND bone meal: a dispenser shoots a random filled
        slot; a sapling is only placed when the cell is empty, bone meal only works on the sapling - every other
        shot fails quietly and costs nothing.
      * the bottom log is PULLED out north by the sticky piston SP0 (8,4,8) (facing south: it extends into the
        empty cell (8,4,9) and pulls (8,4,10) back on retraction). A sticky piston never pulls a sapling (DESTROY
        push reaction), so a young sapling is never harmed. The rod R0 (9,4,9) (sticky piston (10,4,9) facing west)
        then breaks the pulled log.
    Levels 1-6 (y5..10): the 3x3 column round the trunk must stay free, so per level: sticky piston W (6,y,10)
    facing east -> pusher LOG L (7,y,10) (stripped birch log: a log counts as free space for the tree) -> trunk
    (8,y,10) -> empty cell (9,y,10) -> rod R (10,y,10) facing west <- sticky piston E (11,y,10) facing west, with
    OBSIDIAN (12,y,10) behind E. Phase W: W pushes L into the trunk cell and the trunk log into (9,y,10); W pulls L
    back. Phase E: E pushes its rod into (9,y,10) and breaks what is there (the log, or a leaf the tree grew there),
    then pulls it back. If (9,y,10) is not empty when W pushes (a leaf grew there), the push line runs L, log, leaf,
    rod, E-piston into the obsidian and FAILS - nothing breaks; the next E phase clears the leaf and the next W
    phase shifts the log. The leaves of the crown that do not stand in the way stay (they are next to the pusher
    logs, so they never decay) - harmless: leaves count as free space for the next tree.
    Clock: four hoppers in a ring (5,4,4) -> (6,4,4) -> (6,4,5) -> (5,4,5) -> back, ONE item in it (player puts
    1 cobblestone in). The item spends ~8 gt in each hopper (period ~32 gt). Comparator CA (4,4,4) reads (5,4,4):
    phase W (+ SP0, + D); comparator CC (7,4,5) reads (6,4,5), half a period later: phase E (+ R0).
    Power for the 6-high piston columns: a glass zigzag dust staircase climbs beside each column; on every second
    level a dust points into a piston and powers the stone it sits on, which powers the piston one level down.
    Logs, saplings and sticks fall to the hopper floor (y3) and run to the OUTPUT barrel (13,2,11) in the aisle."""
    d = Design(pack, rel, size=(17, 24, 18), gy=1, paving="grass_block")
    T, Z, Y = 8, 10, 4
    X1, Z1, X2, Z2 = 1, 2, 15, 16
    top = 14
    # floor and mechanism platform (y2 / y3) over x 2..12, z 3..15
    for x in range(X1 + 1, X2):
        for z in range(Z1 + 1, Z2):
            d.set(x, 1, z, SS)
    for x in range(2, 13):
        for z in range(3, 16):
            d.set(x, 2, z, SB)
            d.set(x, 3, z, SB)
    walls(d, X1, Z1, X2, Z2, 2, top)
    for (x, z) in ((5, Z1), (9, Z1), (X2, 6), (X2, 10), (X2, 14), (X1, 6), (X1, 10), (X1, 14), (5, Z2), (9, Z2)):
        for y in (3, 4, 5):
            if "cobblestone" in d.get(x, y, z):
                d.set(x, y, z, "glass_pane")
    # ---------------------------------------------------------------- tree cell (level 0)
    d.set(T, Y - 1, Z, "dirt")
    d.set(T - 1, Y, Z, dispenser("east"))                                    # D: saplings + bone meal
    d.set(T, Y, Z - 2, sticky("south"))                                      # SP0
    d.set(T + 1, Y, Z - 1, rod("west"))                                      # R0
    d.set(T + 2, Y, Z - 1, sticky("west"))                                   # RP0
    # ---------------------------------------------------------------- levels 1..6
    for k in range(1, 7):
        y = Y + k
        d.set(T - 2, y, Z, sticky("east"))                                   # W
        d.set(T - 1, y, Z, "stripped_birch_log[axis=x]")                     # L (pusher log)
        d.set(T + 2, y, Z, rod("west"))                                      # R
        d.set(T + 3, y, Z, sticky("west"))                                   # E
        d.set(T + 4, y, Z, OBS)                                              # failsafe
    # W bus (x T-3 feeders / T-4, T-5 zigzag, z = Z)
    for k in (2, 4, 6):
        d.set(T - 3, Y + k, Z, WIRE)
        d.set(T - 3, Y + k - 1, Z, SB)
    zig_w = [(T - 5, Y + 1), (T - 4, Y + 2), (T - 5, Y + 3), (T - 4, Y + 4), (T - 5, Y + 5), (T - 4, Y + 6)]
    for (x, y) in zig_w:
        d.set(x, y, Z, WIRE)
        d.set(x, y - 1, Z, GLASS)
    # E bus (z Z-1 feeders / Z-2, Z-3 zigzag, x = T+3)
    for k in (2, 4, 6):
        d.set(T + 3, Y + k, Z - 1, WIRE)
        d.set(T + 3, Y + k - 1, Z - 1, SB)
    zig_e = [(Z - 3, Y + 1), (Z - 2, Y + 2), (Z - 3, Y + 3), (Z - 2, Y + 4), (Z - 3, Y + 5), (Z - 2, Y + 6)]
    for (z, y) in zig_e:
        d.set(T + 3, y, z, WIRE)
        d.set(T + 3, y - 1, z, GLASS)
    # ---------------------------------------------------------------- clock (hopper ring) and the two phase lines
    d.set(5, Y, 4, hopper("east"))
    d.set(6, Y, 4, hopper("south"))
    d.set(6, Y, 5, hopper("west"))
    d.set(5, Y, 5, hopper("north"))
    for (x, z) in ((5, 4), (6, 4), (6, 5), (5, 5)):
        d.set(x, Y + 1, z, SB)                       # full blocks on top: the ring never sucks up stray items
    d.set(4, Y, 4, comp("east"))                     # CA reads (5,4,4)
    d.set(3, Y, 4, rep("east", 1))
    d.set(7, Y, 5, comp("west"))                     # CC reads (6,4,5)
    d.set(8, Y, 5, rep("west", 1))
    # phase W: x=2 down to z9, east to the W bus foot; row z6 east to D and SP0
    for z in range(4, 10):
        d.set(2, Y, z, WIRE)
    d.set(2, Y, 7, rep("north", 1))
    d.set(3, Y, 9, WIRE)
    for x in range(3, 9):
        d.set(x, Y, 6, WIRE)
    d.set(8, Y, 7, rep("north", 1))                  # into SP0 (8,4,8)
    for z in (7, 8, 9):
        d.set(7, Y, z, WIRE)                         # into D (7,4,10)
    # phase E: east along z5 to x11, up into the E bus; branch x10 south to RP0 (10,4,9)
    for x in (9, 10, 11):
        d.set(x, Y, 5, WIRE)
    d.set(11, Y, 6, WIRE)
    for z in (6, 7, 8):
        d.set(10, Y, z, WIRE)
    for (x, z) in ((7, 7), (7, 8), (7, 9), (10, 6), (10, 7), (10, 8), (8, 7), (11, 6)):
        d.set(x, Y - 1, z, GLASS)                    # dust supports next to hoppers: glass (no hopper lock)
    # ---------------------------------------------------------------- hopper floor (y3) and output
    hop = {(8, 9): "east", (9, 9): "south", (9, 10): "south", (10, 10): "south",
           (7, 11): "east", (8, 11): "east", (9, 11): "east", (10, 11): "east", (11, 11): "east", (12, 11): "down"}
    for (x, z), f in hop.items():
        d.set(x, Y - 1, z, hopper(f))
    d.set(12, 2, 11, hopper("east"))
    output(d, 13, 2, 11)
    # ---------------------------------------------------------------- catwalks (standing y4) and stairs
    # north catwalk z3 (to the clock hopper), south catwalk z13 (to the dispenser); stairs up from the aisle (x13)
    for x in range(2, 13):
        d.set(x, Y - 1, 13, SB)
    for (y, z) in ((2, 7), (3, 6)):
        d.set(13, y, z, stair("spruce", "north"))
    d.set(13, 2, 6, PL)
    for z in (3, 4, 5):
        d.set(13, 2, z, PL)
        d.set(13, 3, z, PL)
    for (y, z) in ((2, 12), (3, 13)):
        d.set(13, y, z, stair("spruce", "south"))
    d.set(13, 2, 13, PL)
    for z in (14, 15):
        d.set(13, 2, z, PL)
        d.set(13, 3, z, PL)
    # ---------------------------------------------------------------- light
    for (x, y, z) in ((2, 4, 3), (12, 4, 3), (2, 4, 13), (12, 4, 13), (2, 4, 15), (12, 4, 15), (13, 4, 4),
                      (13, 4, 15), (4, 4, 12), (11, 4, 13)):
        if d.air(x, y, z) and not d.air(x, y - 1, z):
            lantern(d, x, y, z, hanging=False)
    for (x, z) in ((14, 5), (14, 10), (14, 14)):
        lantern(d, x, top - 1, z)
    roof(d, X1, Z1, X2, Z2, top + 1, axis="z")
    autowire(d)
    front(d, 14, Z1, 8, [
        ["BIRCH TREE", "FARM - QUARK", "Automatic", "Makes: logs"],
        ["BRING: birch", "saplings, bone", "meal (lots), 1", "cobblestone"],
        ["SETUP: 1. Put", "saplings + bone", "meal in the", "dispenser"],
        ["2. Put 1 cobble", "in the clock", "hopper (north", "catwalk)"],
        ["OUTPUT:", "barrel in the", "aisle. Needs", "QUARK mod"]])
    d.farm_test(expect={"minecraft:birch_log": 15},
                inputs={(5, Y, 4): [("minecraft:cobblestone", 1)],
                        (T - 1, Y, Z): [("minecraft:birch_sapling", 16), ("minecraft:bone_meal", 64),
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
    Timer: sugar cane on mud at (3,2,14), observer at its 2nd block (one pulse per 16 random ticks of the cane,
    ~18 minutes - a pod needs 2 growth steps at 1/5 per random tick, so ~86 % of the pods are ripe by then; an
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
    for (x, z) in ((5, Z1), (9, Z1), (X1, 6), (X1, 10), (X2, 6), (X2, 10), (5, Z2), (9, Z2), (13, Z2)):
        for y in (3, 4, 5):
            if "cobblestone" in d.get(x, y, z):
                d.set(x, y, z, "glass_pane")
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
    # collector and output
    d.set(13, 2, Z - 1, hopper("south"))
    d.set(13, 2, Z, hopper("south"))
    d.set(13, 2, Z + 1, hopper("east"))
    output(d, 14, 2, Z + 1)
    # timer (west) and the trigger line: (3,4,12) -> (3,4,11) -> rep (3,4,10) -> H node (3,4,9) -> up (4,5,9)
    #                                    H node -> rep (3,4,8) -> rep (3,4,7) -> R row start (3,4,6)
    p = cane_timer(d, 3, 2, 14, tall=1, hop=None)
    d.set(3, 4, 11, WIRE)
    d.set(3, 4, 10, rep("south", 4))
    d.set(3, 4, 9, WIRE)
    d.set(3, 4, 8, rep("south", 4))
    d.set(3, 4, 7, rep("south", 4))
    for z in range(6, 12):
        if d.air(3, 3, z):
            d.set(3, 3, z, SB)
    glass_case(d, 2, 3, 12, 4, 5, 15 - 1)
    d.set(3, 5, 14, AIR) if False else None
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
        ["It picks + re-", "plants itself", "every ~18 min", "(cane timer)"],
        ["OUTPUT: barrel", "in the aisle.", "Needs QUARK", "mod installed"]])
    label(d, 14, 3, Z + 2, "east", ["PRESS: plant", "now (first", "time, or to", "refill gaps)"])
    label(d, 14, 3, Z + 1, "east", [])  if False else None
    label(d, 15, 2, Z + 1, "east", ["OUTPUT", "cocoa beans", "(refill the", "dispensers)"]) if False else None
    d.farm_test(expect={"minecraft:cocoa_beans": 30},
                inputs={(x, 3, z): [("minecraft:cocoa_beans", 16)] for x in xs for z in (Z - 2, Z + 2)},
                presses=[(14, 3, Z + 3)], ticks=7000)
    return d
