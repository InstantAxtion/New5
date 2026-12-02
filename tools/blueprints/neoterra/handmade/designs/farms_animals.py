"""
Farmworks animal farms (decorations/animalfarms/): stone-brick and spruce barns around proven vanilla (Java 1.21.1)
animal mechanics. What is automatic and what the player does is written on each farm's sign and below.

Redstone conventions used here (1.21.1 block states):
  * observer  facing = the side it WATCHES; it pulses (2 game ticks) out of the opposite face.
  * comparator facing = the side its INPUT comes from (DiodeBlock reads pos.relative(facing)); output goes the other way.
  * dispenser facing = the side it shoots / uses its item into. hopper facing = output side (never up).
  * redstone dust is placed as a cross (all four sides) where it stands alone; a lone dust recomputes to a cross
    anyway and then powers every horizontal neighbour.
Fluids: only lava sources (level=0) are placed, each one held in place by a non-flammable sign or slab under it
(lava cannot flow into a waterloggable block) and solid blocks around it.
"""
from hm import Design, design, AIR

SB = "stone_bricks"
CB = "cobblestone"
LOG = "stripped_spruce_log"
LAVA = "lava[level=0]"
GRASS = "grass_block[snowy=false]"
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"
DUST = "redstone_wire[east=side,north=side,power=0,south=side,west=side]"


# ------------------------------------------------------------------------------------------------- player guides
# Entrance guide board, labels on the spot and a lectern guide book (shared with farms_animals2 / farms_xp).
# The helpers check what the farms depend on: a sign goes only into an air cell, with a solid full block behind it.
_SOFT = ("air", "pane", "fence", "lantern", "door", "sign", "rail", "torch", "hopper", "chest", "slab", "stairs",
         "wall", "bars", "carpet", "water", "lava", "button", "lever", "redstone_wire", "repeater", "comparator",
         "campfire", "bed", "ladder", "composter", "cauldron", "lectern", "pressure_plate", "lily", "carrots",
         "potatoes", "bush", "poppy", "dandelion", "cornflower", "allium", "daisy", "bluet", "orchid")
_STEP = {"north": (0, -1), "south": (0, 1), "east": (1, 0), "west": (-1, 0)}


def _name(state):
    return state.split("[")[0].split(":")[-1]


def _check_sign(d, x, y, z, facing, lines):
    if d.get(x, y, z) != AIR:
        raise ValueError(f"{d.rel}: sign at {(x, y, z)} would replace {d.get(x, y, z)}")
    dx, dz = _STEP[facing]
    back = _name(d.get(x - dx, y, z - dz))
    if any(k in back for k in _SOFT):
        raise ValueError(f"{d.rel}: sign at {(x, y, z)} facing {facing} has no solid block behind it ({back})")
    if len(lines) > 4 or any(len(t) > 15 for t in lines):
        raise ValueError(f"{d.rel}: sign text too long {lines}")


def label(d, x, y, z, facing, lines, wood="spruce"):
    """A wall sign at an interaction spot (input, output, slot, lever, AFK spot...)."""
    _check_sign(d, x, y, z, facing, lines)
    d.sign(x, y, z, facing, lines, wood)


def board(d, x, y, z, facing, signs, wood="spruce"):
    """Entrance guide board: wall signs read LEFT TO RIGHT as the reader (looking at their front) sees them."""
    along = {"north": "west", "south": "east", "east": "north", "west": "south"}[facing]
    sx, sz = _STEP[along]
    for i, lines in enumerate(signs):
        _check_sign(d, x + sx * i, y, z + sz * i, facing, lines)
    d.sign_board(x, y, z, facing, along, signs, wood=wood)


def guide(d, x, y, z, facing, title, pages):
    """Lectern with the full guide book; the reader stands on the `facing` side."""
    import textwrap
    if d.get(x, y, z) != AIR or any(k in _name(d.get(x, y - 1, z)) for k in _SOFT):
        raise ValueError(f"{d.rel}: lectern at {(x, y, z)} needs an air cell on a solid floor")
    long_ = [(i + 1, n) for i, p in enumerate(pages)
             if (n := sum(max(1, len(textwrap.wrap(par, 19))) for par in p.split("\n"))) > 14]
    if long_ or not 3 <= len(pages) <= 6:
        raise ValueError(f"{d.rel}: guide pages too long (page, lines): {long_} / {len(pages)} pages")
    d.guide_book(x, y, z, facing, title, pages)


def logb(axis="y"):
    return f"{LOG}[axis={axis}]"


def slab(b, t="bottom"):
    return f"{b}_slab[type={t},waterlogged=false]"


def stair(b, facing, half="bottom"):
    return f"{b}_stairs[facing={facing},half={half},shape=straight,waterlogged=false]"


def lantern(d, x, y, z, hanging=True):
    d.set(x, y, z, f"lantern[hanging={'true' if hanging else 'false'},waterlogged=false]")


def chest(facing="north"):
    return f"chest[facing={facing},type=single,waterlogged=false]"


def hopper(facing="down"):
    return f"hopper[enabled=true,facing={facing}]"


def dispenser(facing):
    return f"dispenser[facing={facing},triggered=false]"


def observer(facing):
    return f"observer[facing={facing},powered=false]"


# ------------------------------------------------------------------------------------------------- the barn
def barn(d, X1, Z1, X2, Z2, top, door_x, floor="spruce_planks", roof=True, roof_y=None, windows=(),
         back_door_x=None):
    """Stone-brick plinth course, cobble walls up to `top` with stripped-spruce posts every 4 and a log beam on top,
    gable roof (ridge along x) with spruce-plank gables, spruce door in the north wall."""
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
        posts |= {(x, Z1), (x, Z2)}
    for z in range(Z1 + 4, Z2 - 1, 4):
        posts |= {(X1, z), (X2, z)}
    for x in range(X1, X2 + 1):
        for z in (Z1, Z2):
            d.set(x, top, z, logb("x"))
    for z in range(Z1, Z2 + 1):
        for x in (X1, X2):
            d.set(x, top, z, logb("z"))
    for (x, z) in posts:
        for y in range(gy + 1, top + 1):
            d.set(x, y, z, logb("y"))
    for (x, z) in windows:
        d.set(x, 3, z, "glass_pane")
        d.set(x, 4, z, "glass_pane")
    d.door(door_x, gy + 1, Z1, "south", "spruce")
    if back_door_x is not None:
        d.door(back_door_x, gy + 1, Z2, "north", "spruce")
    if roof:
        d.gable(X1, Z1, X2, Z2, roof_y or top + 1, axis="x", end="spruce_planks")


def approach(d, cx, Z1, signs):
    """Controller on the north edge, gravel path to the door, lantern posts and the entrance guide board on the
    barn front east of the door (window panes behind the board are walled up)."""
    for z in range(0, Z1):
        for x in (cx - 1, cx, cx + 1):
            d.set(x, 1, z, "gravel")
    d.hut(cx, 1, 0)
    for x in (cx - 2, cx + 2):
        d.set(x, 2, Z1 - 1, FENCE)
        lantern(d, x, 3, Z1 - 1, hanging=False)
    x0 = cx + 2 + len(signs)                      # facing north the board reads east -> west
    for x in range(cx + 3, x0 + 1):
        for y in (3, 4):
            if "pane" in d.get(x, y, Z1):
                d.set(x, y, Z1, CB)
    board(d, x0, 3, Z1 - 1, "north", signs)


# ================================================================================================ wool
@design("woolfarm")
def woolfarm(pack, rel, L):
    """Observer wool farm (the standard 1.21 design), four stalls side by side.

    Per stall (cell x = c, sheep at (c,5,7)):
        (c,4,7) grass block the sheep stands on     (c,3,7) rail, (c,2,7) hopper under it (line west to the chest)
        (c,4,8) observer facing north (watches the grass)      -> pulses into (c,4,9) stone brick
        (c,5,8) dispenser with shears, facing north (into the sheep)
        (c,5,9) redstone dust on that stone brick: powered by it, it powers the dispenser in front of it
    When the sheep eats the grass (grass -> dirt) its wool grows back at the same moment; the observer sees the grass
    change and the dispenser shears the sheep. The wool lands on the grass block; a HOPPER MINECART on the rail under
    it picks the items up through the grass (hopper minecarts pull items through a full block) and the hopper under
    the rail empties the cart into the chest. The dirt turns back into grass from the grass blocks next to it
    (under the glass walls); lanterns between the stalls keep the light up for that, day and night."""
    d = Design(pack, rel, size=(17, 14, 15), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 13, 8
    cx = 8
    barn(d, X1, Z1, X2, Z2, top, cx, windows=[(3, Z1), (5, Z1), (11, Z1), (13, Z1), (X1, 5), (X2, 5),
                                               (X1, 10), (X2, 10)], roof_y=top + 1)
    cells = (5, 7, 9, 11)
    # machine block x4..12, z6..9
    d.fill(4, 2, 6, 12, 4, 9, SB)
    for x in range(4, 13):
        d.set(x, 2, 7, hopper("west"))                    # collection line -> chest at x3
        d.set(x, 3, 6, AIR)                               # slot to put the hopper minecarts on the rails
        for z in (6, 7, 8):
            d.set(x, 4, z, GRASS)
        d.set(x, 3, 7, "chiseled_stone_bricks" if x in (4, 12) else SB)
        for y in (5, 6):
            d.set(x, y, 6, "glass")                      # front glass
        d.set(x, 5, 8, "glass")
        d.set(x, 6, 8, "glass")
        d.set(x, 7, 6, "glass")
        d.set(x, 7, 7, "glass")
        d.set(x, 7, 8, "glass")
        d.set(x, 5, 9, "glass")
    for x in range(4, 13, 2):                             # walls between the stalls: glass with a lantern on top
        d.set(x, 5, 7, "glass")
        lantern(d, x, 6, 7, hanging=False)
    for c in cells:
        d.set(c, 3, 7, "rail[shape=east_west,waterlogged=false]")
        d.set(c, 5, 7, AIR)
        d.set(c, 6, 7, AIR)
        d.set(c, 4, 8, observer("north"))
        d.set(c, 5, 8, dispenser("north"))
        d.set(c, 4, 9, SB)
        d.set(c, 5, 9, DUST)
    d.set(3, 2, 7, chest("east"))
    d.tag(3, 2, 7, "farm_output")
    d.set(3, 3, 7, AIR)
    d.set(3, 2, 6, AIR)
    d.set(3, 3, 6, AIR)
    for z in (8, 9):
        for y in (2, 3, 4):
            d.set(3, y, z, SB)
    d.set(2, 2, 9, chest("east"))                        # spare chest for shears / minecarts
    d.set(2, 2, 10, "barrel[facing=up,open=false]")
    # back gallery (floor y4) to refill the shears, stairs up on the east side
    d.fill(4, 2, 10, 14, 4, 12, SB)
    for x in range(4, 15):
        d.set(x, 4, 10, "spruce_planks")
        d.set(x, 4, 11, "spruce_planks")
        d.set(x, 4, 12, "spruce_planks")
    for x in (13, 14):
        d.clear(x, 2, 6, x, 6, 9)
        d.set(x, 2, 7, stair("spruce", "south"))
        d.set(x, 2, 8, "spruce_planks")
        d.set(x, 3, 8, stair("spruce", "south"))
        d.set(x, 2, 9, "spruce_planks")
        d.set(x, 3, 9, "spruce_planks")
        d.set(x, 4, 9, "spruce_planks")
    for x in (4, 8, 12):
        lantern(d, x, top - 1, 11)
    for x in (5, 11):
        lantern(d, x, top - 1, 4)
    # tie beams under the roof
    for x in (5, 11):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
    d.set(2, 2, 3, "crafting_table")
    d.set(14, 2, 3, "barrel[facing=up,open=false]")
    d.set(14, 2, 4, "hay_block[axis=y]")
    approach(d, cx, Z1, [
        ["WOOL FARM", "Automatic", "Makes: wool", "(sheep colour)"],
        ["BRING:", "4 sheep", "4 hopper carts", "4 shears"],
        ["SETUP:", "1. Hopper carts", "in the 4 low", "slots (front)"],
        ["2. 1 sheep per", "glass stall", "3. Shears: the", "back dispensers"],
        ["OUTPUT:", "Chest inside", "on the right,", "by the machine"]])
    # labels on the spot
    for c in cells:
        label(d, c, 4, 5, "north", ["Place hopper", "minecart on", "the rail in the", "slot below"])
    label(d, 4, 5, 5, "north", ["SHEEP: 1 per", "stall. Break a", "front glass,", "lead sheep in"])
    for x in (6, 10):
        label(d, x, 6, 9, "south", ["SHEARS: 1 in", "each dispenser", "(behind the", "redstone dust)"])
    label(d, 3, 3, 7, "north", ["OUTPUT:", "wool", "(chest below)"])
    label(d, 2, 3, 9, "east", ["Spare shears", "and carts"])
    guide(d, 10, 2, 3, "south", "Wool Farm Guide", [
        "WOOL FARM\n\nMakes wool, fully automatic once set up. Each sheep gives 1-3 wool roughly every "
        "minute or two (every time it eats the grass under it).\n\n4 stalls, 1 sheep in each.",
        "BRING\n- 4 sheep (the wool keeps the sheep's colour; dye a sheep to change it)\n- 4 hopper "
        "minecarts\n- 4 shears\n\nSpare shears and carts can wait in the chest by the stairs.",
        "SETUP 1/2\n1. Put a hopper minecart on each rail: the rails are in the low slot in the "
        "machine front, one under each stall.\n2. Put one sheep into each stall: break a front "
        "glass, lead the sheep in, put the glass back.",
        "SETUP 2/2\n3. Take the stairs on the left up to the back gallery and put shears into each of "
        "the 4 dispensers (behind the redstone dust).\n\nDone. The wool goes to the chest on the right "
        "side of the machine.",
        "HOW IT WORKS\nA sheep eats the grass under it and its wool grows back. An observer sees the "
        "grass turn to dirt and fires the dispenser, which shears the sheep. The hopper cart under the "
        "grass pulls the wool down into the hopper line.",
        "TIPS\n- Shears wear out: refill the dispensers now and then.\n- Keep the lanterns: the dirt "
        "only turns back to grass in the light.\n- One sheep per stall.\n- The farm only runs while "
        "its chunk is loaded."])
    d.farm_test(expect={"minecraft:white_wool": 4}, ticks=10000,
                inputs={(c, 5, 8): [("minecraft:shears", 1)] for c in cells},
                spawns=[("minecraft:sheep", c, 5, 7, 1) for c in cells]
                + [("minecraft:hopper_minecart", c, 3, 7, 1) for c in cells])
    return d


# ================================================================================================ chicken
@design("chickencooker")
def chickencooker(pack, rel, L):
    """Automatic cooked-chicken farm (the classic egg-dispenser + lava-blade cooker).

    Breeder pen (feet y6): chickens stand on a floor of 18 hoppers (y5) that funnel every egg they lay into the
    hopper (8,5,6) and down (8,4,6) into the dispenser D = (8,4,7), facing south.
    Clock: redstone torch (6,4,7) on the block (7,4,7) -> dust -> repeater (6,4,5) -> dust -> repeater (7,4,6) back
    into (7,4,7). Repeater facing = its input side. Both at 4 ticks: period 36 ticks, the torch never burns out;
    every time (7,4,7) is powered, D (next to it) throws an egg. 1 in 8 eggs hatches.
    Chick chamber (8,4,8): a bottom slab (chickens stand at y4.5) with a lava source at y5 right over it (lava cannot
    flow into the slab). Chicks (0.35 high) live under the lava; a grown chicken (0.7 high, after 20 min) reaches into
    it and burns. A HOPPER MINECART on the rail under the slab (8,3,8) pulls the drops through the slab one per tick
    (a plain hopper takes one item and then waits 8 ticks while the rest bounce up into the lava and burn); the
    hopper under the rail empties the cart into the chest at (6,2,8). Some drops still burn."""
    d = Design(pack, rel, size=(17, 15, 14), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 11, 8
    cx = 8
    barn(d, X1, Z1, X2, Z2, top, cx, windows=[(3, Z1), (4, Z1), (12, Z1), (13, Z1), (X1, 8), (X2, 8)],
         back_door_x=None)
    # solid machine core under the pen and around the cooker
    d.fill(3, 2, 4, 12, 4, 6, SB)
    d.fill(6, 2, 7, 10, 5, 10, SB)
    # breeder pen: hopper floor y5, glass walls y6..7
    for x in range(4, 13):
        d.set(x, 5, 5, hopper("south"))
        d.set(x, 5, 6, hopper("east" if x < cx else "west"))
    d.set(cx, 5, 6, hopper("down"))                       # R
    d.set(cx, 4, 6, hopper("south"))                      # into the dispenser
    for x in range(3, 14):
        for y in (6, 7):
            d.set(x, y, 4, "glass")
            d.set(x, y, 7, "glass")
    for z in (5, 6):
        for y in (6, 7):
            d.set(3, y, z, "glass")
            d.set(13, y, z, "glass")
    for x in (3, 13):
        for z in (4, 7):
            d.set(x, 5, z, SB)
    d.set(3, 5, 5, SB)
    d.set(3, 5, 6, SB)
    d.set(13, 5, 5, SB)
    d.set(13, 5, 6, SB)
    d.fill(3, 2, 4, 3, 4, 6, SB)
    d.fill(13, 2, 4, 13, 4, 6, SB)
    d.fill(4, 5, 4, 12, 5, 4, SB)
    d.set(cx, 6, 4, "spruce_fence_gate[facing=north,in_wall=false,open=false,powered=false]")
    d.set(cx, 7, 4, AIR)
    d.fill(4, 5, 7, 12, 5, 7, SB)
    # dispenser and its clock: torch + 2 repeaters at 4 ticks (period 36 game ticks: the torch toggles less than
    # 8 times in 60 ticks, so it never burns out). It starts by itself when the blocks are placed.
    d.set(cx, 4, 7, dispenser("south"))
    bt = cx - 1                                            # (7,4,7): the block that powers the dispenser
    d.set(bt, 4, 7, SB)
    d.set(bt - 1, 4, 6, DUST)
    d.set(bt - 1, 4, 5, "repeater[delay=4,facing=south,locked=false,powered=false]")
    d.set(bt - 1, 4, 4, DUST)
    d.set(bt, 4, 4, DUST)
    d.set(bt, 4, 5, DUST)
    d.set(bt, 4, 6, "repeater[delay=4,facing=north,locked=false,powered=false]")
    # service corridors west (x6) and east (x10) of the cooker
    d.fill(cx - 2, 3, 7, cx - 2, 5, 10, AIR)
    d.fill(cx - 2, 2, 9, cx - 2, 2, 10, AIR)
    d.set(cx - 2, 2, 7, AIR)
    d.fill(cx + 2, 2, 7, cx + 2, 5, 10, AIR)
    d.set(bt - 1, 4, 7, "redstone_wall_torch[facing=west,lit=true]")
    # chick chamber (8,4,8): bottom slab floor, lava source right above it, glass on the east side
    d.set(cx, 4, 8, slab("stone_brick"))
    d.set(cx, 5, 8, LAVA)
    d.set(cx + 1, 4, 8, "glass")
    d.set(cx + 1, 5, 8, "glass")
    # hopper minecart on the rail under the slab: it pulls the drops through the slab one per tick (a plain
    # hopper takes one item and then waits 8 ticks - the rest would bounce up into the lava and burn);
    # the hopper under the rail empties the cart into the chest
    d.set(cx, 3, 8, "rail[shape=north_south,waterlogged=false]")
    d.set(cx + 1, 3, 8, AIR)                              # slot to put the cart on the rail
    d.set(cx, 2, 8, hopper("west"))
    d.set(cx - 1, 2, 8, hopper("west"))
    d.set(cx - 2, 2, 8, chest("east"))
    d.tag(cx - 2, 2, 8, "farm_output")
    # the cooker housing above the lava
    d.fill(cx - 1, 6, 8, cx + 1, 6, 10, SB)
    d.set(cx, 7, 9, "chiseled_stone_bricks")
    # gallery to the pen gate (y5 deck along z3) with stairs from the east
    for x in range(3, 12):
        d.set(x, 5, 3, "spruce_planks")
    d.set(12, 4, 3, stair("spruce", "west"))
    d.set(13, 3, 3, stair("spruce", "west"))
    d.fill(12, 2, 3, 12, 3, 3, "spruce_planks")
    d.set(13, 2, 3, "spruce_planks")
    d.set(14, 2, 3, stair("spruce", "west"))
    lantern(d, 3, 6, 3, hanging=False)
    # room furniture
    d.set(2, 2, 9, chest("east"))
    d.set(2, 2, 10, "barrel[facing=up,open=false]")
    d.set(14, 2, 9, "hay_block[axis=y]")
    d.set(14, 2, 10, "composter[level=0]")
    d.set(2, 2, 3, "crafting_table")
    for x in (4, 12):
        lantern(d, x, top - 1, 9)
    lantern(d, cx, top - 1, 5)
    for x in (5, 11):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
    approach(d, cx, Z1, [
        ["CHICKEN COOKER", "Automatic", "Makes: cooked", "chicken"],
        ["BRING:", "10+ chickens", "1 hopper", "minecart"],
        ["SETUP:", "1. Chickens in", "the upper pen", "(balcony gate)"],
        ["2. Hopper cart", "on the rail by", "the lava (low", "slot, east)"],
        ["OUTPUT:", "Chest in the", "narrow aisle", "right of cooker"]])
    label(d, cx - 1, 6, 3, "north", ["PUT CHICKENS", "IN through this", "gate (seeds", "lure them)"])
    label(d, cx + 2, 3, 7, "east", ["HOPPER CART:", "put it on the", "rail in the low", "slot (left)"])
    label(d, cx - 2, 3, 8, "west", ["OUTPUT:", "cooked chicken", "and feathers", "(chest below)"])
    guide(d, 4, 2, 10, "north", "Chicken Cooker Guide", [
        "CHICKEN COOKER\n\nMakes cooked chicken and feathers, automatic. Hens lay eggs, a dispenser "
        "throws them, 1 egg in 8 hatches, and each chick is cooked when it grows up.\nFirst chicken "
        "after ~20 min.",
        "BRING\n- 10 or more chickens (more hens = more eggs)\n- 1 hopper minecart\n\nOptional: seeds "
        "to lure the chickens up the stairs.",
        "SETUP\n1. Take the stairs (left) to the balcony; lead the chickens into the pen through the "
        "gate.\n2. In the aisle left of the cooker put the hopper minecart on the rail in the low "
        "slot (sign).",
        "HOW IT WORKS\nThe pen floor is hoppers: eggs go into the dispenser. A redstone clock fires it "
        "every 2 s. Chicks live under a lava block above a slab; a grown chicken reaches into the lava "
        "and cooks. The cart pulls the drops through the slab.",
        "TIPS\n- The builder places the lava: check it is there before you start.\n- Never remove "
        "the slab under the lava.\n- Some drops still burn.\n- Chicks only grow while the chunk is "
        "loaded."])
    # the real cycle: 64 eggs are thrown (~8 chicks hatch), the chicks grow up in 24000 ticks and are cooked
    d.farm_test(expect={"minecraft:cooked_chicken": 2}, ticks=25500,
                inputs={(cx, 5, 6): [("minecraft:egg", 64)]},
                spawns=[("minecraft:hopper_minecart", cx, 3, 8, 1), ("minecraft:chicken", 6, 6, 5, 3)])
    return d



# ================================================================================================ cows
@design("cowbreeder")
def cowbreeder(pack, rel, L):
    """Cow breeding pen with a calf trap (semi-automatic: the PLAYER breeds the cows with wheat; the rest is
    automatic). Output is RAW beef + leather (cook it in the smoker by the chest) - a lava blade does not work for
    cows: a 10-heart cow jumps around in the lava for a second and its drops fly up into the lava and burn.

    Pen x4..14 z5..7, grass floor y5 (feet y6). Its south side z8 is a 1-high slot (ceiling y7) floored with OPEN
    trapdoors (y5), and behind it a 1-high grass strip z9 (bait: grass is where cows like to wander). Adults (1.4
    high) cannot enter the slot. Mob pathfinding treats an open trapdoor as floor, so a calf (0.7 high) heading for
    the bait strip walks onto the trapdoors and drops through them into the channel below.
    Channel y4 on a MUD floor (y3, 14/16 high), x4..14: water sources z6 (under the pen), flowing z7 (lvl 1),
    z8 (lvl 2, under the trapdoors), z9 (lvl 3); z10 is a dry kill row (rails stop the flowing water - flowing water
    cannot enter a waterloggable block). The shallow current pushes everything south: calves (pushed 0.014 b/t,
    walking only ~0.004 b/t in water) cannot get back north, items float to the dry row. Under z9/z10 the ceiling
    is y5 (grass/stone), so on mud the room is 1.125 high: a calf fits, a grown cow (1.4) does not. When it grows up
    there the game can only nudge it ~0.2 blocks, finds no room, and its eyes (1.3 above the feet, >= y5.175) are in
    the ceiling block: it suffocates. Drops lie on the mud of the dry row (or float there); the hoppers under the mud
    (y2, a mud block is not a full collision cube so hoppers pull items through it) carry them west to the chest
    at (3,2,11) in the back aisle. Adults never enter the slot; the 2 breeders stay in the pen."""
    d = Design(pack, rel, size=(19, 14, 15), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 17, 13, 8
    cx = 9
    barn(d, X1, Z1, X2, Z2, top, cx, windows=[(3, Z1), (5, Z1), (13, Z1), (15, Z1), (X1, 6), (X2, 6),
                                               (X1, 11), (X2, 11)])
    cols = range(4, 15)
    # pen platform (z4..7) and trap block (z8..10): stone y2..4, grass y5 under the pen, stall block y5..7 behind
    d.fill(3, 2, 4, 15, 4, 10, SB)
    d.fill(3, 5, 4, 15, 5, 7, GRASS)
    d.fill(3, 5, 8, 15, 7, 10, SB)
    for x in range(3, 16):
        d.set(x, 6, 4, FENCE)
    for z in range(5, 8):
        d.set(3, 6, z, FENCE)
        d.set(15, 6, z, FENCE)
    d.set(cx, 6, 4, "spruce_fence_gate[facing=north,in_wall=false,open=false,powered=false]")
    trapdoor = "spruce_trapdoor[facing=north,half=bottom,open=true,powered=false,waterlogged=false]"
    for x in cols:
        for z in range(6, 11):
            d.set(x, 3, z, "mud")                         # channel floor (14/16 high)
        d.set(x, 4, 6, "water[level=0]")                  # sources under the pen; z7..9 fill with flowing water
        d.clear(x, 4, 7, x, 4, 9)
        d.set(x, 4, 10, "rail[shape=east_west,waterlogged=false]")   # dry kill row: the water stops here
        d.set(x, 2, 10, hopper("west"))                   # under the mud of the dry row
        d.set(x, 5, 8, trapdoor)                          # open trapdoors: calves drop through
        d.set(x, 6, 8, AIR)                               # the slot (1 high)
        d.set(x, 5, 9, GRASS)                             # bait strip, also the channel ceiling
        d.set(x, 6, 9, AIR)
        d.set(x, 7, 8, "polished_andesite")
        d.set(x, 7, 9, "polished_andesite")
    for x in range(3, 16):
        d.set(x, 4, 11, logb("x"))                        # beam over the aisle, closes the dry row
        for z in (8, 9, 10):
            d.set(x, 8, z, slab("polished_andesite"))
    d.set(3, 2, 10, hopper("south"))
    d.set(3, 2, 11, chest("south"))
    d.tag(3, 2, 11, "farm_output")
    d.set(4, 2, 11, "smoker[facing=south,lit=false]")
    # deck + stairs up to the pen gate (east end, from the back aisle)
    for x in range(3, 14):
        d.set(x, 5, 3, "spruce_planks")
    d.fill(14, 2, 3, 14, 3, 3, "spruce_planks")
    d.set(14, 4, 3, stair("spruce", "west"))
    d.set(15, 2, 3, "spruce_planks")
    d.set(15, 3, 3, stair("spruce", "west"))
    d.set(16, 2, 3, stair("spruce", "west"))
    lantern(d, 3, 6, 3, hanging=False)
    # aisle furniture and light
    d.set(16, 2, 12, "hay_block[axis=y]")
    d.set(16, 3, 12, "hay_block[axis=y]")
    d.set(15, 2, 12, "barrel[facing=up,open=false]")
    d.set(2, 2, 12, "crafting_table")
    for x in (5, 13):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
    for (x, z) in ((5, 12), (13, 12)):
        lantern(d, x, top - 1, z)
    for x in (3, 15):
        lantern(d, x, 7, 6, hanging=False)               # on the pen fence posts
    approach(d, cx, Z1, [
        ["COW BREEDER", "You breed, it", "harvests. Makes", "beef, leather"],
        ["BRING:", "2+ cows", "wheat", "(fuel: smoker)"],
        ["SETUP:", "1. Lead cows up", "the back stairs", "into the pen"],
        ["2. Feed them", "wheat. Calves", "drop through", "the trapdoors"],
        ["OUTPUT:", "Chest in the", "back aisle", "(west end)"]])
    label(d, 16, 4, 3, "south", ["COWS: up these", "stairs, in at", "the pen gate.", "Breed: wheat"])
    label(d, cx, 7, 7, "north", ["CALF TRAP: keep", "the trapdoors", "OPEN. Calves", "drop, grow, die"])
    label(d, 3, 3, 11, "south", ["OUTPUT: raw", "beef, leather", "(smoker beside", "it: cook beef)"])
    guide(d, 7, 2, 12, "north", "Cow Breeder Guide", [
        "COW BREEDER\n\nSemi-automatic: YOU breed the cows with wheat, the calf trap does the rest. Makes "
        "raw beef and leather (cook the beef in the smoker by the chest).",
        "BRING\n- 2 or more cows (lead them)\n- wheat to breed them\n- fuel for the smoker\n\nNo carts "
        "or tools needed.",
        "SETUP\n1. Walk round to the back aisle and up the stairs on the east side to the deck.\n2. "
        "Lead the cows through the pen gate.\n3. Feed two cows wheat: a calf is born. Repeat every "
        "5 minutes.",
        "HOW IT WORKS\nThe pen's back side is a low slot (1 block high) floored with open trapdoors. "
        "Calves walk in, take the trapdoors for floor and drop into a shallow water channel. Adults "
        "don't fit in the slot.",
        "The water pushes the calves back into low cells on a mud floor. When a calf grows up there it "
        "has no room and dies. The drops go into the hoppers under the mud and on to the chest.",
        "TIPS\n- Keep 2 adults in the pen to breed.\n- Keep the trapdoors open.\n- No lava blade: the "
        "drops would burn.\n- Calves need 20 min to grow up; the chunk must stay loaded."])
    # realistic test: newborn calves in the pen (they must find the trap themselves) and the 2 breeders
    calves = [(5, 6, 5), (7, 6, 7), (9, 6, 6), (11, 6, 5), (13, 6, 7), (6, 6, 6)]
    d.farm_test(expect={"minecraft:beef": 3, "minecraft:leather": 1}, ticks=30000,
                spawns=[("minecraft:cow", x, y, z, 1, True) for (x, y, z) in calves]
                + [("minecraft:cow", 8, 6, 5, 1), ("minecraft:cow", 10, 6, 7, 1)],
                entities=[("minecraft:cow", 2)])
    return d


# ================================================================================================ honey
@design("honeyfarm")
def honeyfarm(pack, rel, L):
    """Automatic honeycomb farm: three beehives in the north wall of a honey house, facing a flower garden.

    Per hive H = (a,4,10), front (north) open into a 1x1 niche (a,4,9) over a hopper (a,3,9):
        observer O = (a+1,4,10) facing west (watches H)  -> pulses east into dust (a+2,4,10) -> (a+2,4,11)
        -> (a+1,4,11) -> into the dispenser D = (a,4,11) behind the hive, facing north, loaded with shears.
    Every honey level change makes D try to shear; shears only work on a full hive (honey_level 5): the hive drops
    3 honeycomb (no bees angered - no player involved) and resets. The comb pops out of the hive into the only free
    spaces: down into the hopper under H (a,3,10) or out of the front into the niche, onto the hopper (a,3,9).
    Both run down into the hopper line (y2) west to the chest at (3,2,10)."""
    d = Design(pack, rel, size=(19, 14, 17), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 10, 17, 15, 7
    cx = 9
    hives = (4, 8, 12)
    barn(d, X1, Z1, X2, Z2, top, 16, windows=[(X1, 12), (X2, 12), (6, Z2), (12, Z2)])
    # machine wall z9..11
    d.fill(2, 2, 9, 16, 5, 11, SB)
    d.fill(2, 2, 9, 16, 2, 9, "mossy_stone_bricks")
    for x in range(4, 16):
        d.set(x, 2, 10, hopper("west"))
    for a in hives:
        d.set(a, 4, 10, "beehive[facing=north,honey_level=0]")
        d.set(a, 4, 9, AIR)                               # niche the bees fly out of
        d.set(a, 5, 9, slab("spruce", "top"))
        d.set(a, 3, 9, hopper("south"))
        d.set(a, 3, 10, hopper("down"))
        d.set(a + 1, 4, 10, observer("west"))
        d.set(a + 2, 4, 10, DUST)
        d.set(a + 2, 4, 11, DUST)
        d.set(a + 1, 4, 11, DUST)
        d.set(a, 4, 11, dispenser("north"))
        d.set(a, 5, 11, AIR)
        for x in (a + 1, a + 2):
            d.set(x, 5, 11, "glass")                      # look onto the redstone
    for x in range(2, 17):
        d.set(x, 5, 10, logb("x"))
        d.set(x, 6, 10, CB)
        d.set(x, 6, 9, stair("spruce", "south"))           # little canopy over the hive niches
    for x in (2, 16):
        d.set(x, 6, 9, stair("spruce", "south"))
    d.set(3, 2, 10, chest("south"))
    d.tag(3, 2, 10, "farm_output")
    for (x, z) in ((2, 11), (3, 11), (16, 11), (2, 10), (16, 10), (16, 9)):
        d.clear(x, 2, z, x, 3, z)
    d.door(16, 2, 9, "south", "spruce")
    d.set(16, 4, 9, SB)
    # inside: walkway z12..14, workbench, honey station
    d.set(2, 2, 14, "crafting_table")
    d.set(3, 2, 14, "barrel[facing=up,open=false]")
    d.set(14, 2, 14, "cauldron")
    d.set(15, 2, 14, chest("north"))
    for x in (5, 9, 13):
        lantern(d, x, top - 1, 13)
    for x in (5, 9, 13):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
    # flower garden z3..8, low wall with a gate at the north
    flowers = ("poppy", "dandelion", "cornflower", "allium", "oxeye_daisy", "azure_bluet", "blue_orchid",
               "lily_of_the_valley")
    for z in range(3, 9):
        for x in range(2, 17):
            d.set(x, 1, z, "grass_block")
            if x in (8, 9, 10) or z == 8 or x == 16:
                d.set(x, 1, z, "gravel" if x == 9 or z == 8 or x == 16 else "grass_block")
            elif (x + z) % 2 == 0:
                d.set(x, 2, z, flowers[(x * 3 + z) % len(flowers)])
    for x in range(1, 18):
        d.set(x, 2, 2, "mossy_cobblestone_wall[east=low,north=none,south=none,up=false,waterlogged=false,west=low]")
    for z in range(3, 10):
        d.set(1, 2, z, "mossy_cobblestone_wall[east=none,north=low,south=low,up=false,waterlogged=false,west=none]")
        d.set(17, 2, z, "mossy_cobblestone_wall[east=none,north=low,south=low,up=false,waterlogged=false,west=none]")
    for x in (8, 9, 10):
        d.set(x, 2, 2, AIR)
    for x in (7, 11):
        for y in (2, 3, 4):
            d.set(x, y, 2, logb("y"))
    for x in range(7, 12):
        d.set(x, 5, 2, logb("x"))
    lantern(d, 9, 4, 2)
    for (x, z) in ((2, 3), (16, 3)):
        d.set(x, 2, z, FENCE)
        lantern(d, x, 3, z, hanging=False)
    d.set(15, 2, 3, "composter[level=0]")
    d.set(3, 2, 3, "barrel[facing=up,open=false]")
    for z in (0, 1):
        for x in (8, 9, 10):
            d.set(x, 1, z, "gravel")
    d.hut(cx, 1, 0)
    # entrance guide board: a planked stretch of the garden wall right of the gate
    for x in range(12, 17):
        d.set(x, 2, 2, "mossy_stone_bricks")
        d.set(x, 3, 2, "spruce_planks")
        d.set(x, 4, 2, slab("spruce"))
    board(d, 16, 3, 1, "north", [
        ["HONEY FARM", "Automatic", "Makes:", "honeycomb"],
        ["BRING:", "9 bees (3 per", "hive)", "3 shears"],
        ["SETUP:", "1. Lure bees in", "with a flower:", "they move in"],
        ["2. Put shears", "in the 3", "dispensers in", "the honey house"],
        ["OUTPUT:", "Chest in the", "honey house,", "west end"]])
    d.set(3, 3, 10, "glass")                          # (a chest only opens under a non-solid block)
    for a in hives:
        label(d, a, 3, 12, "south", ["SHEARS: 1 in", "the dispenser", "above"])
    label(d, 3, 3, 11, "south", ["OUTPUT:", "honeycomb", "(chest below)"])
    guide(d, 13, 2, 14, "north", "Honey Farm Guide", [
        "HONEY FARM\n\nMakes honeycomb, automatic: 3 combs each time a hive is full. With 3 bees per "
        "hive and flowers right outside, a hive fills in a few minutes.",
        "BRING\n- 9 bees (3 per hive)\n- 3 shears\n\nBees follow you while you hold a flower: lure "
        "them into the garden.",
        "SETUP\n1. Lure the bees into the flower garden. Bees without a home move into the free hives "
        "in the house wall.\n2. Inside the house put one shears into each of the 3 dispensers "
        "behind the hives (signs).",
        "HOW IT WORKS\nAn observer watches each hive. When the honey level changes it fires the "
        "dispenser; shears only work on a full hive, which then drops 3 honeycomb. The comb falls into "
        "hoppers and runs to the chest.",
        "TIPS\n- No player is involved, so the bees never get angry.\n- Keep the flowers: bees need "
        "them to make honey.\n- Refill the shears now and then.\n- Rain and night keep bees home."])
    d.farm_test(expect={"minecraft:honeycomb": 3}, ticks=11000,
                inputs={(a, 4, 11): [("minecraft:shears", 1)] for a in hives},
                spawns=[("minecraft:bee", a, 4, 6, 3) for a in hives])
    return d


# ================================================================================================ goats
@design("goatfarm")
def goatfarm(pack, rel, L):
    """Goat barn: a ramming wall of logs for goat horns, milking in the vestibule. PLAYER-operated, honestly:

    A goat only rams a mob it can reach in a straight walkable line 4-7 blocks long (PrepareRamNearestTarget walks
    out from the target and stops at the first non-walkable block), so a bait mob behind a log is never charged,
    and a bait in front of the logs is hit instead of the logs. The vanilla way is the player as bait: stand on the
    hopper line with your back to the log wall (z12) and side-step when a goat charges; it hits the logs (logs are in
    the snaps_goat_horn tag) and drops a horn onto the hopper line (y1, z11), which runs west into the chest at
    (2,1,11). Each goat has only TWO horns (not renewable): breed the goats with wheat for more. Milk: use a bucket
    on a goat."""
    d = Design(pack, rel, size=(19, 14, 17), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 17, 15, 7
    cx = 9
    barn(d, X1, Z1, X2, Z2, top, cx, floor="coarse_dirt",
         windows=[(4, Z1), (6, Z1), (12, Z1), (14, Z1), (X1, 8), (X2, 8), (X1, 11), (X2, 11)])
    # vestibule z3..4, wall with a door at z5 (goats jump fences)
    for x in range(2, 17):
        for y in range(2, top):
            d.set(x, y, 5, CB if y > 2 else SB)
        d.set(x, top - 1, 5, logb("x"))
    d.door(cx, 2, 5, "south", "spruce")
    for x in (4, 14):
        d.set(x, 3, 5, "glass_pane")
        d.set(x, 4, 5, "glass_pane")
    # pen floor: grass, hopper line in front of the ramming wall (oak logs, 2 high), hay stacked behind
    for x in range(2, 17):
        for z in range(6, 15):
            d.set(x, 1, z, "grass_block")
    for x in range(3, 16):
        d.set(x, 1, 11, hopper("west"))
        d.set(x, 2, 12, "oak_log[axis=x]")
        d.set(x, 3, 12, "oak_log[axis=x]")
    d.set(2, 1, 11, chest("east"))
    d.tag(2, 1, 11, "farm_output")
    d.set(2, 2, 11, AIR)
    for x in range(2, 17):
        for z in (13, 14):
            d.set(x, 2, z, "hay_block[axis=y]")
            d.set(x, 3, z, "hay_block[axis=y]" if (x + z) % 3 else AIR)
    # milking stall / feed corner in the vestibule
    d.set(2, 2, 3, "barrel[facing=up,open=false]")
    d.set(3, 2, 3, "cauldron")
    d.set(16, 2, 3, "hay_block[axis=y]")
    d.set(16, 2, 4, "composter[level=0]")
    for x in (5, 13):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
    for (x, z) in ((5, 8), (13, 8), (9, 8), (9, 13), (5, 13), (13, 13), (9, 3)):
        lantern(d, x, top - 1, z)
    approach(d, cx, Z1, [
        ["GOAT BARN", "Player-run", "Makes: goat", "horns, milk"],
        ["BRING:", "2+ goats", "wheat (breed)", "bucket (milk)"],
        ["SETUP:", "1. Lead goats", "into the pen", "(inner door)"],
        ["2. Stand by the", "log wall. Step", "aside when a", "goat charges"],
        ["OUTPUT: horns", "go to the chest", "at the west end", "of the hoppers"]])
    label(d, cx - 1, 3, 4, "north", ["GOATS IN", "through this", "door (on a", "lead)"])
    label(d, cx, 3, 11, "north", ["STAND HERE,", "back to logs.", "Step aside when", "a goat charges"])
    d.set(2, 2, 12, SB)
    label(d, 2, 2, 11, "north", ["OUTPUT:", "goat horns", "(chest below)"])
    guide(d, 6, 2, 3, "south", "Goat Barn Guide", [
        "GOAT BARN\n\nPLAYER-RUN: nothing here works without you. Makes goat horns (when a goat rams "
        "the log wall) and milk (bucket on a goat).",
        "BRING\n- 2 or more goats (on a lead)\n- wheat to breed them\n- a bucket for milk",
        "SETUP\n1. Lead the goats through the inner door into the pen.\n2. Stand on the hopper line "
        "with your back to the log wall (sign).\n3. When a goat charges, step aside: it hits the "
        "logs and drops a horn onto the hoppers.",
        "HOW IT WORKS\nGoats ram a target 4-7 blocks away. If you dodge, the goat hits the oak logs "
        "and loses a horn. The hoppers carry it to the chest at the west end.",
        "TIPS\n- Each goat has only 2 horns: breed more goats for more horns.\n- Goats jump high: "
        "that's why the pen has a wall and a door, not a fence.\n- Screaming goats give other horn "
        "sounds."])
    # nothing is produced without the player (see above): the test checks the goats live in the pen without
    # breaking it (ramming wall and collection line intact)
    d.farm_test(expect={}, ticks=2400, spawns=[("minecraft:goat", 9, 2, 8, 4)],
                blocks=[(x, 2, 12, "minecraft:oak_log") for x in range(3, 16)]
                + [(x, 1, 11, "minecraft:hopper") for x in range(3, 16)] + [(cx, 2, 5, "minecraft:spruce_door")])
    return d




# ================================================================================================ turtles
@design("turtlefarm")
def turtlefarm(pack, rel, L):
    """Turtle beach (player-run, honestly: nothing here can be collected automatically).

    A two-deep pool of water SOURCES (x3..15, z11..14, y0..1, every cell a source, so nothing flows) and a sand beach
    (y1, z6..10) inside a lit fence. Breed two turtles with seagrass: the pregnant one swims home and lays 1-4 eggs on
    this beach (its home is where it was first brought/hatched - lead them here as babies or hatch them here). Eggs
    hatch on sand, fastest at night; the hatchlings drop a turtle scute each when they grow up (~20 min) - pick them
    up on the beach or in the pool. Lanterns keep zombies (which trample eggs) from spawning."""
    d = Design(pack, rel, size=(19, 12, 17), gy=1, paving="grass_block")
    cx = 9
    # pool
    for x in range(2, 17):
        for z in range(10, 16):
            for y in (0, 1):
                d.set(x, y, z, SB if y == 1 else "stone")
    for x in range(3, 16):
        for z in range(11, 15):
            d.set(x, 0, z, "water[level=0]")
            d.set(x, 1, z, "water[level=0]")
    for x in range(3, 16):
        d.set(x, 1, 10, "sand")                           # the beach runs into the water
        d.set(x, 0, 10, "sandstone")
    # beach
    for x in range(2, 17):
        for z in range(5, 10):
            d.set(x, 1, z, "sand")
            d.set(x, 0, z, "sandstone")
    for (x, z) in ((3, 6), (15, 6), (4, 9), (14, 8)):
        d.set(x, 2, z, "dead_bush")
    # fence with lantern posts and a gate
    for x in range(1, 18):
        for z in (4, 16):
            d.set(x, 2, z, FENCE)
    for z in range(4, 17):
        for x in (1, 17):
            d.set(x, 2, z, FENCE)
    for (x, z) in ((1, 4), (17, 4), (1, 10), (17, 10), (1, 16), (17, 16), (5, 16), (13, 16), (5, 4), (13, 4)):
        d.set(x, 2, z, SB)
        lantern(d, x, 3, z, hanging=False)
    d.set(cx, 2, 4, "spruce_fence_gate[facing=north,in_wall=false,open=false,powered=false]")
    for x in range(1, 18):
        d.set(x, 1, 16, SB)
        d.set(x, 1, 4, "sand")
    for z in range(4, 17):
        d.set(1, 1, z, SB if z >= 10 else "sand")
        d.set(17, 1, z, SB if z >= 10 else "sand")
    # beach hut on the west: spruce posts, slab roof, chest for scutes, seagrass barrel
    for (x, z) in ((2, 5), (5, 5), (2, 8), (5, 8)):
        for y in (2, 3, 4):
            d.set(x, y, z, logb("y"))
    for x in range(1, 7):
        for z in range(4, 10):
            d.set(x, 5, z, slab("spruce"))
    for x in range(2, 6):
        d.set(x, 5, 5, "spruce_planks")
        d.set(x, 5, 8, "spruce_planks")
    lantern(d, 3, 4, 6)
    d.set(3, 2, 5, chest("south"))
    d.tag(3, 2, 5, "farm_output")
    d.set(4, 2, 5, "barrel[facing=up,open=false]")
    d.set(2, 2, 6, stair("spruce", "west"))
    d.set(2, 2, 7, stair("spruce", "west"))
    # entrance
    for z in range(0, 4):
        for x in (cx - 1, cx, cx + 1):
            d.set(x, 1, z, "gravel")
    d.hut(cx, 1, 0)
    # entrance guide board on a little notice board right of the path
    for x in (11, 15):
        d.set(x, 2, 3, logb("y"))
    for x in range(11, 16):
        d.set(x, 3, 3, "spruce_planks")
        d.set(x, 4, 3, slab("spruce"))
    board(d, 15, 3, 2, "north", [
        ["TURTLE BEACH", "Player-run", "Makes: turtle", "scutes, eggs"],
        ["BRING:", "turtle eggs", "(silk touch) or", "2 turtles"],
        ["SETUP:", "1. Hatch eggs", "on this sand:", "it's then home"],
        ["2. Grown up?", "Feed 2 turtles", "seagrass: they", "lay eggs here"],
        ["OUTPUT:", "Scutes drop as", "babies grow up:", "pick them up"]])
    label(d, 3, 3, 5, "east", ["SCUTES: pick", "them up on the", "beach, store", "them here"])
    label(d, 4, 3, 5, "west", ["SEAGRASS", "(to breed the", "turtles) in", "this barrel"])
    guide(d, 5, 2, 6, "east", "Turtle Beach Guide", [
        "TURTLE BEACH\n\nPLAYER-RUN: nothing is collected automatically. Makes turtle scutes (for "
        "turtle helmets and potions) and turtle eggs.",
        "BRING\n- turtle eggs (mine them with silk touch) or 2 turtles\n- seagrass to breed them",
        "SETUP\n1. Place the eggs on the sand and let them hatch (fastest at night): a turtle "
        "always returns to the beach where it hatched.\n2. When grown, feed 2 turtles seagrass: "
        "one comes back and lays 1-4 eggs here.",
        "OUTPUT\nEach baby turtle drops 1 scute when it grows up (about 20 min). Pick the scutes up on "
        "the beach or in the pool and keep them in the chest in the beach hut.",
        "TIPS\n- Turtles brought from elsewhere lay their eggs at THEIR home beach: hatch them here.\n"
        "- Don't walk on the eggs.\n- The lanterns keep zombies away (they trample eggs).\n- The "
        "builder fills the pool: check it."])
    d.set(cx + 1, 2, 4, SB)
    lantern(d, cx + 1, 3, 4, hanging=False)
    # the turtles live on the beach and in the pool; the pool stays sources, the beach stays sand
    d.farm_test(expect={}, ticks=1200, spawns=[("minecraft:turtle", 9, 2, 7, 2)],
                blocks=[(x, 1, z, "minecraft:water") for x in (3, 9, 15) for z in (11, 14)]
                + [(x, 1, z, "minecraft:sand") for x in (6, 9, 12) for z in (6, 8)])
    return d
