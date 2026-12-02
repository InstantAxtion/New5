"""
Farmworks Quark resource farms (decorations/resourcefarms/, pack "FarmworksQuark"): fully automatic block
generators that use Quark's IRON ROD as a block breaker, with everything collected into chests.

Checked in the jars (Quark 4.1-489 / Zeta 1.1-41, NeoForge 1.21.1):
  * quark:iron_rod (IronRodBlock extends EndRodBlock, properties ...forceSolidOn()): when a piston pushes a rod
    whose `facing` is the push direction, Zeta's piston resolver puts the block in front of the rod on the
    piston's destroy list (MoveResult.BREAK) if it is pushable and not in #quark:iron_rod_immune. The vanilla piston
    code then calls Block.dropResources(state, level, pos, blockEntity) - the block's loot table WITHOUT a tool:
    stone drops COBBLESTONE (no silk touch), cobblestone/basalt/concrete drop themselves, clay drops 4 clay balls,
    mud drops mud. The rod moves into the freed cell; a STICKY piston pulls it back (a plain piston would leave it
    there). forceSolidOn = the rod "blocks motion", so water and lava can never wash it away (an end rod could be).
  * Dispensers Place Blocks: every BlockItem whose dispenser behaviour is the default one gets a placing
    behaviour (blacklist water/lava/fire). It places the block in front of the dispenser (BlockItem.place); if the
    cell is taken it fails quietly and keeps the item (OptionalDispenseItemBehavior: nothing is spat out).

Redstone conventions (Java block states): observer facing = the side it WATCHES, pulse (2 gt) out of its back;
piston facing = push direction; repeater facing = the side its INPUT comes from (DiodeBlock reads
pos.relative(facing)), delay 4 = 8 game ticks; dust powers the block under it and the block it points at, never
the block above; a sticky piston needs a pulse longer than 2 gt or it drops its block.

The clock (all farms): the torch clock from the chicken cooker - block B, a redstone torch on B's west face, a dust
and repeater loop (4 repeaters at delay 4) back into B. B is powered for 42 gt and unpowered for 42 gt; it starts
by itself when the blocks are placed. Pistons are extended while B is powered and retracted for 42 gt, which is
longer than lava needs to flow back into a generator cell (30 gt).

Only water / lava SOURCE blocks are placed; cells described as "flow" are left as air and fill in game.
"""
import textwrap

from hm import Design, design, AIR

SB = "stone_bricks"
CB = "cobblestone"
LOG = "stripped_spruce_log"
GLASS = "glass"
WATER = "water[level=0]"
LAVA = "lava[level=0]"
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


# --------------------------------------------------------------------------------------------- block states
def logb(axis="y"):
    return f"{LOG}[axis={axis}]"


def slab(b, t="bottom"):
    return f"{b}_slab[type={t},waterlogged=false]"


def stair(b, facing, half="bottom"):
    return f"{b}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"


def rod(f):
    return f"quark:iron_rod[connected=false,facing={f}]"


def spiston(f):
    return f"sticky_piston[extended=false,facing={f}]"


def hopper(f):
    return f"hopper[enabled=true,facing={f}]"


def observer(f):
    return f"observer[facing={f},powered=false]"


def dispenser(f):
    return f"dispenser[facing={f},triggered=false]"


def rep(inp, delay=4):
    """Repeater whose INPUT comes from side `inp` (output on the opposite side)."""
    return f"repeater[delay={delay},facing={inp},locked=false,powered=false]"


def dust(n="none", e="none", s="none", w="none"):
    return f"redstone_wire[east={e},north={n},power=0,south={s},west={w}]"


DNS = dust(n="side", s="side")
DEW = dust(e="side", w="side")


def chest(f="north"):
    return f"chest[facing={f},type=single,waterlogged=false]"


def lantern(d, x, y, z, hanging=True):
    d.set(x, y, z, f"lantern[hanging={'true' if hanging else 'false'},waterlogged=false]")


def output(d, x, y, z, f="north"):
    d.set(x, y, z, chest(f))
    d.tag(x, y, z, "farm_output")


# --------------------------------------------------------------------------------------------- clock
def torch_clock(d, bx, y, bz, k=4, sup=SB):
    """Torch clock around B = (bx, y, bz): wall torch on B's west face, the loop runs north of B over x = bx-1..bx
    (dust, k repeaters at delay 4, a dust corner, dust back, one repeater into B). B is powered for 2 + 8*(k+1) gt
    and unpowered for as long. Supports go under every loop cell. B's east and south sides are free for outputs.
    The dust cells (bx, y, bz-2 .. bz-k-1) carry B's signal 8 gt EARLY (one repeater before B)."""
    tx = bx - 1
    d.set(bx, y, bz, SB)
    d.set(tx, y, bz, "redstone_wall_torch[facing=west,lit=true]")
    far = bz - (2 + k)
    cells = {(tx, bz - 1): DNS, (tx, far): dust(e="side", s="side"), (bx, far): dust(w="side", s="side")}
    for i in range(1, k + 1):
        cells[(tx, bz - 1 - i)] = rep("south")
    for zz in range(far + 1, bz - 1):
        cells[(bx, zz)] = DNS
    cells[(bx, bz - 1)] = rep("north")
    for (x, z), st in cells.items():
        d.set(x, y, z, st)
        d.set(x, y - 1, z, sup)
    d.set(bx, y - 1, bz, sup)


# --------------------------------------------------------------------------------------------- building kit
def shell(d, X1, Z1, X2, Z2, top, door_x, windows=(), roof=True, floor="smooth_stone"):
    """Stone-brick plinth, cobble walls up to `top` with stripped-spruce corner / mid posts and a log beam at the
    top, gable roof (ridge along x), door in the north wall."""
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            edge = x in (X1, X2) or z in (Z1, Z2)
            d.set(x, 1, z, SB if edge else floor)
            for y in range(2, top + 1):
                d.set(x, y, z, (SB if y == 2 else CB) if edge else AIR)
    posts = {(X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2)}
    for x in range(X1 + 4, X2 - 1, 4):
        posts |= {(x, Z1), (x, Z2)}
    for z in range(Z1 + 4, Z2 - 1, 4):
        posts |= {(X1, z), (X2, z)}
    for (x, z) in posts:
        for y in range(2, top):
            d.set(x, y, z, logb())
    for x in range(X1, X2 + 1):
        for z in (Z1, Z2):
            d.set(x, top, z, logb("x"))
    for z in range(Z1 + 1, Z2):
        for x in (X1, X2):
            d.set(x, top, z, logb("z"))
    for (x, z) in windows:
        if (x, z) not in posts:
            for y in (3, 4):
                d.set(x, y, z, "glass_pane")
    d.door(door_x, 2, Z1, "north", "spruce")
    if roof:
        d.gable(X1, Z1, X2, Z2, top + 1, axis="x", stairs="spruce_stairs", ridge="spruce_slab", end="spruce_planks")
    return posts


_VEC = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0),
        "down": (0, -1, 0)}
_LEFT_TO_RIGHT = {"north": "west", "south": "east", "east": "north", "west": "south"}
_TECH = ("redstone", "repeater", "comparator", "piston", "observer", "dispenser", "dropper", "hopper", "rail",
         "lever", "button", "torch", "iron_rod", "note_block")


def _nm(d, x, y, z):
    return d.get(x, y, z).split(":")[-1].split("[")[0]


def _solid(d, x, y, z):
    n = _nm(d, x, y, z)
    return n.endswith(("bricks", "cobblestone", "planks", "_log", "glass", "smooth_stone", "chest", "barrel",
                       "furnace", "stone", "_wood", "dispenser", "andesite", "basalt", "terracotta", "block"))


def label(d, x, y, z, facing, lines):
    """Wall sign with up to 4 lines of <= 15 characters, checked: free cell, solid block behind it, nothing aimed
    at it."""
    assert len(lines) <= 4 and all(len(t) <= 15 for t in lines), lines
    assert d.air(x, y, z), f"sign at {(x, y, z)}: cell not free ({d.get(x, y, z)})"
    dx, dy, dz = _VEC[facing]
    assert _solid(d, x - dx, y - dy, z - dz), f"sign {(x, y, z)}: nothing solid behind ({d.get(x - dx, y, z - dz)})"
    for (vx, vy, vz) in _VEC.values():
        n = _nm(d, x + vx, y + vy, z + vz)
        assert n not in ("observer", "piston", "sticky_piston", "dispenser"), f"sign {(x, y, z)} next to {n}"
    d.sign(x, y, z, facing, lines, wood="spruce")


def board(d, x, y, z, facing, signs):
    """Entrance guide board: a row of wall signs read left to right, starting at the left-most sign."""
    sx, _, sz = _VEC[_LEFT_TO_RIGHT[facing]]
    for i, lines in enumerate(signs):
        label(d, x + sx * i, y, z + sz * i, facing, lines)


def _page(text):
    out = []
    for para in text.split("\n"):
        out += textwrap.wrap(para, 19) or [""]
    assert len(out) <= 14, f"page too long ({len(out)} lines): {text[:40]}"
    return "\n".join(out)


def guide(d, x, y, z, facing, title, pages):
    """Lectern with the written guide (no redstone part next to it: a lectern pulses when a page is turned)."""
    assert 3 <= len(pages) <= 6
    assert d.air(x, y, z), f"lectern {(x, y, z)} not free"
    for (cx, cy, cz) in ((x, y, z), (x, y - 1, z)):
        for (dx, dy, dz) in _VEC.values():
            n = _nm(d, cx + dx, cy + dy, cz + dz)
            assert not any(k in n for k in _TECH), f"lectern {(x, y, z)}: {n} next to it"
    d.guide_book(x, y, z, facing, title, [_page(p) for p in pages], author="Farmworks Quark")


def entrance(d, door_x, Z1, signs, cx=None):
    """Controller on the north edge, gravel path to the door, lantern posts and the guide board on the north wall
    left of the door (as seen from the path)."""
    cx = door_x if cx is None else cx
    for z in range(0, Z1):
        for x in (cx - 1, cx, cx + 1):
            d.set(x, 1, z, "gravel")
    d.hut(cx, 1, 0)
    for x in (door_x - 2, door_x + 2):
        d.set(x, 2, Z1 - 1, FENCE)
        lantern(d, x, 3, Z1 - 1, hanging=False)
    # board: left of the door seen from outside (= east side, x > door_x), reading towards the door
    board(d, door_x + 1 + len(signs), 4, Z1 - 1, "north", signs) if False else None
    n = len(signs)
    board(d, door_x + n, 4, Z1 - 1, "north", signs)


QUARK_NOTE = "Needs the Quark mod (iron rod"


# ================================================================================================ cobblestone
def vertical_gen_frame(d, xs, gz, gy=3, x0=None, x1=None):
    """The common machine of the vertical-breaker generators (cobble, basalt, concrete): generator cells G at
    (x, gy, gz) for x in xs, iron rod above each (gy+1, facing down), sticky piston (gy+2, facing down), clock dust on
    the pistons and the blocks between them (gy+3), fed from the torch clock's B at (x0-2, gy+3, gz)."""
    x0 = xs[0] if x0 is None else x0
    x1 = xs[-1] if x1 is None else x1
    for x in range(x0 - 1, x1 + 1):
        if x in xs:
            d.set(x, gy + 1, gz, rod("down"))
            d.set(x, gy + 2, gz, spiston("down"))
        else:
            d.set(x, gy + 2, gz, SB)
        d.set(x, gy + 3, gz, DEW)
    d.set(x1 + 1, gy + 3, gz, "chiseled_stone_bricks")
    torch_clock(d, x0 - 2, gy + 3, gz)


@design("autocobble")
def autocobble(pack, rel, L):
    """Automatic cobblestone generator: six cells broken by Quark iron rods on a clock.

    Per cell x = 6..11 (cross-section along z):
        z8  F  falling water (flow) from the source S (x,4,8), into the pit (x,2,8)  - never spreads sideways
        z9  G  the generator cell (y3); hopper under it (y2); iron rod above (y4, facing down); sticky piston (y5)
        z10 L  lava source (solid above, below and behind)
    Clock (B powered 42 gt / off 42 gt) -> dust on the pistons -> rods push down into G and break the cobblestone;
    the drop is pushed onto the hopper and runs west along the hopper line into the chest (5,2,7). The rod is pulled
    back, lava flows into G (30 gt), touches the falling water and turns into cobblestone (LiquidBlock.
    shouldSpreadLiquid). 6 blocks per 84 gt = about 5000 cobblestone an hour."""
    d = Design(pack, rel, size=(17, 16, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 12, 7
    cx = 9
    shell(d, X1, Z1, X2, Z2, top, cx, windows=[(11, Z1), (12, Z1), (13, Z1), (X1, 5), (X2, 5), (X2, 9)])
    xs = list(range(6, 12))
    gz = 9
    d.fill(5, 2, 7, 12, 5, 11, SB)                 # machine block
    for x in xs:
        d.set(x, 2, gz, hopper("west"))
        d.set(x, 3, gz, CB)                        # G (pre-filled)
        d.set(x, 3, gz + 1, LAVA)
        d.set(x, 4, gz - 1, WATER)                 # S
        d.clear(x, 2, gz - 1, x, 3, gz - 1)        # F + pit (flow)
        for y in (2, 3, 4):
            d.set(x, y, 7, GLASS)                  # look at the water column
        d.set(x, 5, 7, "polished_andesite")
    vertical_gen_frame(d, xs, gz)
    d.set(5, 2, gz, hopper("north"))
    d.set(5, 2, 8, hopper("north"))
    output(d, 5, 2, 7, "north")
    d.set(5, 3, 7, SB)
    d.hut(cx, 1, 0)
    d.farm_test(expect={"minecraft:cobblestone": 64}, ticks=2400)
    return d


# ================================================================================================ basalt
@design("autobasalt")
def autobasalt(pack, rel, L):
    """Automatic basalt generator: four cells G (x = 6, 8, 10, 12; y4, z9) on soul soil, blue ice between them
    (x = 7, 9, 11) and in front (z8), lava source behind (z10, on stone bricks). Lava flowing into G over soul soil
    next to blue ice turns into basalt (LiquidBlock.shouldSpreadLiquid). Rods break it from above as in autocobble;
    the drop lands on the soul soil and a HOPPER MINECART on the rail under the soul soil (y2) pulls it through the
    block at once (hopper minecarts suck up to 2 blocks above the rail); the floor hopper under each rail (y1) empties
    the cart into the hopper line -> chest. Rails are north-south and separated by blocks, so they never join."""
    d = Design(pack, rel, size=(19, 17, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 17, 12, 8
    cx = 9
    shell(d, X1, Z1, X2, Z2, top, cx, windows=[(12, Z1), (13, Z1), (14, Z1), (X1, 5), (X2, 5)])
    xs = [6, 8, 10, 12]
    gz, gy = 9, 4
    d.fill(5, 1, 7, 13, gy + 1, 11, SB)
    for x in range(6, 13):
        d.set(x, 1, gz, hopper("west"))
        if x in xs:
            d.set(x, 2, gz, "rail[shape=north_south,waterlogged=false]")
            d.set(x, 3, gz, "soul_soil")
            d.set(x, gy, gz, "basalt[axis=y]")     # G (pre-filled)
            d.set(x, gy, gz + 1, LAVA)
            d.set(x, 2, gz - 1, GLASS)              # watch the cart
            d.set(x, 3, gz - 1, GLASS)
        else:
            d.set(x, gy, gz, "blue_ice")
            d.set(x, 2, gz, "polished_basalt[axis=y]")
        d.set(x, gy, gz - 1, "blue_ice")
        for y in (2, 3, gy):
            d.set(x, y, 7, GLASS)
        d.set(x, gy + 1, 7, "polished_basalt[axis=x]")
    vertical_gen_frame(d, xs, gz, gy)
    for z in (gz, 8, 7):
        d.set(5, 1, z, hopper("north"))
    output(d, 5, 1, 6, "north")
    d.hut(cx, 1, 0)
    d.farm_test(expect={"minecraft:basalt": 48}, ticks=2400,
                spawns=[("minecraft:hopper_minecart", x, 2, gz, 1) for x in xs])
    return d


# ================================================================================================ concrete
@design("autoconcrete")
def autoconcrete(pack, rel, L):
    """Automatic concrete maker: six cells C (x = 6..11; y3, z9). A dispenser in front of each (z8, facing south)
    places concrete powder into C (Quark: dispensers place blocks); C touches the falling water column behind it
    (z10, from the source S (x,4,10) into the pit (x,2,10)), so the powder is placed as concrete at once
    (ConcretePowderBlock.getStateForPlacement). The rod above breaks it, the hopper under C collects it.
    Timing: the dispensers' dust (y4 on top of them) is tapped from the clock loop one repeater BEFORE B, so they fire
    8 gt before the pistons: dispense (C is empty, the rods are up) -> 4 gt later concrete -> 4 gt later the rods
    come down and break it -> 42 gt later the rods go up again. A dispenser firing while its cell is taken keeps its
    powder (Quark's placing behaviour fails quietly)."""
    d = Design(pack, rel, size=(17, 16, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 12, 7
    cx = 9
    shell(d, X1, Z1, X2, Z2, top, cx, windows=[(11, Z1), (12, Z1), (13, Z1), (X1, 5), (X2, 5), (X2, 9)])
    xs = list(range(6, 12))
    gz = 9
    d.fill(5, 2, 8, 12, 5, 11, SB)
    for x in xs:
        d.set(x, 2, gz, hopper("west"))
        d.set(x, 3, gz, AIR)                       # C
        d.set(x, 4, gz + 1, WATER)
        d.clear(x, 2, gz + 1, x, 3, gz + 1)        # falling water + pit (flow)
        d.set(x, 3, gz - 1, dispenser("south"))
        d.set(x, 4, gz - 1, DEW)
        d.set(x, 5, gz - 1, GLASS)
        d.set(x, 2, gz - 1, "polished_andesite")
    vertical_gen_frame(d, xs, gz)
    # dispenser line: tap the loop dust (4,6,6) -> (5,6,6) -> down (5,5,7) -> down (5,4,8) -> east over the dispensers
    d.set(4, 6, 6, dust(n="side", s="side", e="side"))
    d.set(5, 6, 6, dust(w="side", s="side"))
    d.set(5, 5, 6, SB)
    d.set(5, 5, 7, dust(n="side", s="side"))
    d.set(5, 4, 7, SB)
    d.set(5, 4, 8, dust(n="side", e="side"))
    d.set(5, 3, 8, GLASS)
    d.set(5, 5, 8, AIR)
    d.set(5, 2, gz, hopper("north"))
    d.set(5, 2, 8, hopper("north"))
    output(d, 5, 2, 7, "north")
    d.hut(cx, 1, 0)
    d.farm_test(expect={"minecraft:white_concrete": 48}, ticks=2400,
                inputs={(x, 3, gz - 1): [("minecraft:white_concrete_powder", 64)] for x in xs})
    return d


# ================================================================================================ stone
@design("autostone")
def autostone(pack, rel, L):
    """Automatic stone works: a stone generator broken by iron rods, plus a furnace line that smelts the drops.

    Generator (y5, z9), cells G at x = 6, 8, 9, 11 with water sources W at x = 7, 10 between them (G W G  G W G),
    lava sources above every G (y6), hoppers under all of them (y4). Broken G: water from W runs in (5 gt) - the
    hopper under it is solid, all other sides are closed, so it stays put - then the lava above flows down into the
    water and makes STONE (LavaFluid.spreadTo). The rods come in from the front (z8, facing south; sticky pistons
    z7), powered through the block row z6 with the clock dust on top (y6).
    An iron rod breaks blocks like an explosion without a tool: stone drops COBBLESTONE (no silk touch). So the
    hopper line (y4) carries cobblestone east; under each of its hoppers a tap hopper (y3) feeds a furnace (y2)
    that smelts it back into STONE; the hopper under each furnace (y1) sends the stone into the chest STONE.
    Fuel goes into the hopper in front of each furnace (z8). Cobblestone the furnaces cannot take runs on to the
    chest COBBLE at the end of the line."""
    d = Design(pack, rel, size=(17, 17, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 12, 9
    cx = 9
    shell(d, X1, Z1, X2, Z2, top, cx, windows=[(11, Z1), (12, Z1), (13, Z1), (X1, 5), (X2, 5)])
    gy, gz = 5, 9
    gs = [6, 8, 9, 11]
    d.fill(5, 4, 8, 12, 7, 11, SB)
    d.fill(5, 1, 9, 12, 3, 11, SB)
    for x in range(6, 12):
        d.set(x, 4, gz, hopper("east"))
        d.set(x, 3, gz, hopper("down"))
        d.set(x, 2, gz, "furnace[facing=north,lit=false]")
        d.set(x, 1, gz, hopper("east"))
        if x in gs:
            d.set(x, gy, gz, "stone")                  # G (pre-filled)
            d.set(x, gy + 1, gz, LAVA)
            d.set(x, gy, gz + 1, rod("north"))
            d.set(x, gy, gz + 2, spiston("north"))
        else:
            d.set(x, gy, gz, WATER)
        d.set(x, gy, gz - 1, GLASS)
        d.set(x, 7, gz + 2, DEW)                       # clock line on the blocks over the pistons
        d.clear(x, 3, 8, x, 4, 8)
        d.set(x, 2, gz - 1, hopper("south"))           # fuel
    d.set(12, 4, gz, hopper("north"))
    output(d, 12, 4, 8, "north")                       # COBBLE overflow
    d.set(12, 5, 8, GLASS)
    d.set(12, 1, gz, hopper("north"))
    output(d, 12, 1, 8, "north")                       # STONE
    torch_clock(d, 4, 7, 11)                           # B (4,7,11), loop over x3..4 z5..10
    d.set(5, 7, 11, DEW)
    d.set(12, 7, 11, "chiseled_stone_bricks")
    d.hut(cx, 1, 0)
    d.farm_test(expect={"minecraft:stone": 24}, ticks=3000,
                inputs={(x, 2, gz - 1): [("minecraft:coal", 16)] for x in range(6, 12)})
    return d
