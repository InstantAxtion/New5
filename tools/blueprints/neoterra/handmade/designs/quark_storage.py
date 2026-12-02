"""
Farmworks Quark: farm STORAGE HUB (decorations/craftfarms/storagehub) - Quark pipes and crates.

Mechanics checked in Quark 4.1-489 (decompiled org.violetmoon.quark.addons.oddities.*):

  quark:pipe / quark:encased_pipe (PipeBlockEntity, same behaviour; encased = glass case, a full block)
    * Pipes never PULL. Items get in when a hopper (or any inserter: dropper, another pipe) pushes into them, or when
      a thrown item flies into an open pipe end. A hopper can always insert while the pipe is not powered.
    * Each item crosses a pipe in 10 ticks. Halfway it picks its exit, in this order:
        1. DOWN  - if the block below accepts it (container with room for it, or another pipe);
        2. STRAIGHT on (only when it came in sideways);
        3. the other horizontal sides, in random order;
        4. UP;
        5. nowhere -> the item is shot out of the pipe as an item entity (flies on, away from where it came in).
      "Accepts" is checked with the real insert rules, so a filter hopper (41 + 4 named sticks) only takes its own
      item, and a full crate is skipped - the item simply travels on. Pipes route into ANY adjacent container or
      pipe on those sides, so nothing but the intended containers may touch a pipe (checked in this file).
    * NO power needed. A redstone signal next to a pipe switches it OFF (it shoots its items out). Nothing powers
      the pipes here. A pipe holding more than 16 items breaks - one hopper feeds the whole line (2.5 items/s),
      so a pipe never holds more than 2.
  quark:crate[open=false] (CrateBlockEntity)
    * One block, 640 items in total of ANY mix of item types (config maxItems = 640, i.e. 10 stacks' worth, but
      any number of different items). Hoppers / pipes insert from every side; hoppers can pull from it too.

THE HUB (21 x 13, entrance north):
    INPUTS  - inside: chest (2,3,7) on hopper (2,2,7) -> merge hopper (2,2,8)
            - outside (west wall): farm INLET chest (0,3,8) on hopper (0,2,8) -> wall hopper (1,2,8) -> (2,2,8)
              (farm hopper lines, droppers, hopper minecarts' unloaders and Quark pipes all push into that chest
              or that hopper)
    RISER   - merge hopper (2,2,8) pushes east into encased pipes (3,2..5,8): the only exit is UP (all sides are
              plain blocks), at the top the only side is east.
    SORTING - pipe trunk (4..18,5,8). Four filter slices at x = 5, 8, 11, 14 (the proven 41-item hopper filter of
              the vanilla item sorter, designs/farms_craft.py itemsorter):
                F  (x,4,8)   filter hopper under the trunk, facing north into air (never pushes). Slot 1: 41 of
                             its item, slots 2-5: one named stick each -> accepts only its item, so the pipe drops
                             exactly that item down into it (rule 1) and lets everything else run on.
                G  (x,3,8)   hopper under F, facing down into the SORTED CRATE (x,2,8); locked by K except for a
                             moment when F holds 42 -> takes one item.
                K' (x,4,9) comparator reading F -> dust (x,4,10) -> (x+1,3,10) -> (x+1,3,9) -> side of
                K  (x+1,3,8) comparator facing east, subtract, back = composter[level=1] (x+2,3,8), out west to G.
              A full sorted crate: G fills, F fills to 64, then that item travels on into the mixed crates.
    MIXED   - at x = 18 the trunk drops down (18,4..3,8) and runs north along x = 18 at y = 3 over four MIXED
              crates (18,2,8..5): each item falls into the first crate with room (rule 1).
    OVERFLOW- the last pipe (18,3,4) sits on the overflow barrel (18,2,4). If even that is full, items are shot
              out of the pipe end onto the floor in the corner (nothing breaks).
    TAKE OUT- every crate and the barrel opens from the aisle (crates face the aisle along the back and the east
              wall); hoppers / pipes can also pull from the crates to feed other buildings.
"""
from hm import Design, design, AIR

SB = "stone_bricks"
CB = "cobblestone"
LOG = "stripped_spruce_log"
PA = "polished_andesite"
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"
CRATE = "quark:crate[open=false]"
PIPE = "quark:pipe"
EPIPE = "quark:encased_pipe"

CONTAINERS = ("chest", "hopper", "barrel", "quark:crate", "composter", "dropper", "dispenser", "furnace",
              "smoker", "blast_furnace", "brewing_stand", "shulker_box", "crafter", "lectern")

# (item id, crate name) for the four filter slices, west -> east
SORT = [("wheat", "WHEAT"), ("carrot", "CARROTS"), ("potato", "POTATOES"), ("beetroot", "BEETROOT")]
SLICES = (5, 8, 11, 14)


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


WIRE_Z = wire(n="side", s="side")


def label(d, x, y, z, facing, lines):
    d.sign(x, y, z, facing, lines, "spruce")


# ------------------------------------------------------------------------------------------------ pipes
def _is_pipe(st):
    return st.startswith("quark:pipe") or st.startswith("quark:encased_pipe")


def _is_container(st):
    name = st.split("[")[0].replace("minecraft:", "")
    return name in CONTAINERS


DIRS = {"north": (0, 0, -1), "south": (0, 0, 1), "east": (1, 0, 0), "west": (-1, 0, 0), "up": (0, 1, 0),
        "down": (0, -1, 0)}


def connect_pipes(d, pipes):
    """Write each pipe's connection booleans the way Quark computes them (pipe or container next to it = true),
    and assert that only the intended containers touch the pipes."""
    for (x, y, z), kind in pipes.items():
        props = {}
        for name, (dx, dy, dz) in DIRS.items():
            nx, ny, nz = x + dx, y + dy, z + dz
            st = d.get(nx, ny, nz) if d.bp.inside(nx, ny, nz) else AIR
            props[name] = "true" if (st != AIR and (_is_pipe(st) or _is_container(st))) else "false"
        extra = ",waterlogged=false" if kind == PIPE else ""
        d.set(x, y, z, f"{kind}[down={props['down']},east={props['east']},north={props['north']},"
                       f"south={props['south']},up={props['up']},west={props['west']}{extra}]")


# ================================================================================================ storage hub
@design("storagehub")
def storagehub(pack, rel, L):
    """Farm storage hub: inlet chests -> Quark pipe riser -> pipe trunk over 4 filter slices (sorted crates) ->
    4 mixed crates -> overflow barrel. See the module docstring for the routing rules it relies on."""
    d = Design(pack, rel, size=(21, 14, 13), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 19, 11, 7
    cx = 10
    gy = 1
    # ---------------------------------------------------------------- shell (stone-brick plinth, cobble, posts)
    for x in range(X1, X2 + 1):
        for z in range(Z1, Z2 + 1):
            d.set(x, gy, z, SB if x in (X1, X2) or z in (Z1, Z2) else "spruce_planks")
    for y in range(gy + 1, top + 1):
        for x in range(X1, X2 + 1):
            for z in range(Z1, Z2 + 1):
                if x in (X1, X2) or z in (Z1, Z2):
                    d.set(x, y, z, SB if y == gy + 1 else CB)
                else:
                    d.set(x, y, z, AIR)
    posts = {(X1, Z1), (X2, Z1), (X1, Z2), (X2, Z2), (6, Z1), (14, Z1), (6, Z2), (14, Z2), (X1, 6), (X2, 6)}
    for x in range(X1, X2 + 1):
        for z in (Z1, Z2):
            d.set(x, top, z, logb("x"))
    for z in range(Z1, Z2 + 1):
        for x in (X1, X2):
            d.set(x, top, z, logb("z"))
    for (x, z) in posts:
        for y in range(gy + 2, top + 1):
            d.set(x, y, z, logb("y"))
    # aisle floor: spruce planks with a smooth-stone runner along the crates
    for x in range(2, 18):
        d.set(x, gy, 7, "smooth_stone")
    for z in range(3, 8):
        d.set(17, gy, z, "smooth_stone")
    # windows: front and the two gable walls (high, clear of the inlet)
    for x in (3, 4, 8, 12, 16, 17):
        for y in (3, 4):
            d.set(x, y, Z1, "glass_pane")
    for z in (4, 5):
        for y in (4, 5):
            d.set(X1, y, z, "glass_pane")
            d.set(X2, y, z, "glass_pane")
    d.door(cx, gy + 1, Z1, "south", "spruce")
    d.gable(X1, Z1, X2, Z2, top + 1, axis="x", end="spruce_planks")
    # tie beams with lanterns (lanterns away from the pipes)
    for x in (4, 10, 16):                                    # back windows above the filter circuits
        d.set(x, 5, Z2, "glass_pane")
    for x in (3, 7, 13, 17):
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))
        lantern(d, x, top - 1, 5)

    pipes = {}

    # ---------------------------------------------------------------- inputs
    # inside input chest (counter height) on its hopper -> merge hopper
    d.set(2, 2, 7, hopper("south"))
    d.set(2, 3, 7, chest("north"))
    d.set(2, 2, 8, hopper("east"))                          # merge hopper -> riser
    d.set(2, 3, 8, SB)                                      # nothing above the merge hopper
    d.set(2, 4, 8, SB)
    d.set(2, 5, 8, SB)
    for y in (2, 3, 4, 5):
        d.set(2, y, 9, SB)
    # outside farm inlet on the west wall: chest on a hopper -> hopper in the wall -> merge hopper
    d.set(0, 2, 8, hopper("east"))
    d.set(0, 3, 8, chest("west"))
    d.set(X1, 2, 8, hopper("east"))
    d.set(0, 2, 9, "spruce_stairs[facing=south,half=bottom,shape=straight,waterlogged=false]")
    d.set(0, 2, 7, "spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
    label(d, 0, 4, 8, "west", ["FARM INLET", "hopper lines,", "pipes, minecart", "unloaders -> in"])
    lantern(d, 0, 4, 6, hanging=False)
    d.set(0, 3, 6, FENCE)
    d.set(0, 2, 6, FENCE)
    # ---------------------------------------------------------------- riser (encased = see the items climb)
    for y in (2, 3, 4, 5):
        pipes[(3, y, 8)] = EPIPE
        d.set(4, y, 8, SB if y < 5 else AIR)                # x = 4 below the trunk: plain blocks
        d.set(3, y, 9, SB)
    d.set(4, 2, 8, SB)
    d.set(3, 6, 8, AIR)
    label(d, 4, 4, 7, "north", ["<- ITEMS RISE", "in the glass", "pipe, then run", "along the line"])
    # ---------------------------------------------------------------- trunk
    for x in range(4, 19):
        pipes[(x, 5, 8)] = PIPE
    # ---------------------------------------------------------------- filter slices
    inputs = {}
    for i, (item, name) in enumerate(SORT):
        x = SLICES[i]
        d.set(x, 4, 8, hopper("north"))                       # F
        d.set(x, 3, 8, hopper("down"))                        # G
        d.set(x, 2, 8, CRATE)
        d.tag(x, 2, 8, "farm_output")
        d.set(x, 4, 9, comparator("north"))                   # K'
        d.set(x, 3, 9, PA)
        d.set(x, 4, 10, wire(n="side", e="side"))            # D1
        d.set(x, 3, 10, PA)
        d.set(x + 1, 3, 10, wire(n="side", w="up"))          # D2
        d.set(x + 1, 2, 10, PA)
        d.set(x + 1, 4, 10, AIR)
        d.set(x + 1, 3, 9, WIRE_Z)                            # D3
        d.set(x + 1, 2, 9, PA)
        d.set(x + 1, 3, 8, comparator("east", "subtract"))    # K
        d.set(x + 1, 2, 8, SB)
        d.set(x + 2, 3, 8, "composter[level=1]")
        d.set(x + 2, 2, 8, SB)
        d.set(x + 1, 4, 8, "chiseled_stone_bricks")
        d.set(x + 2, 4, 8, "glass")
        d.set(x + 2, 2, 9, SB)
        d.set(x + 2, 3, 9, "glass")
        label(d, x + 1, 4, 7, "north", [f"{name} v", "sorted crate", "filter hopper:", "41 + 4 sticks"])
        d.item_frame(x + 1, 2, 7, "north", f"minecraft:{item}")
        inputs[(x, 4, 8)] = [(f"minecraft:{item}", 41)] + [("minecraft:stick", 1)] * 4
    # x = 17: plain column between the last slice and the drop
    for y in (2, 3, 4):
        d.set(17, y, 8, SB)
        d.set(17, y, 9, SB)
    # ---------------------------------------------------------------- mixed crates + overflow along the east wall
    pipes[(18, 4, 8)] = PIPE
    for z in range(4, 9):
        pipes[(18, 3, z)] = PIPE
    for z in range(5, 9):
        d.set(18, 2, z, CRATE)
        d.tag(18, 2, z, "farm_output")
    d.set(18, 2, 4, "barrel[facing=west,open=false]")
    d.tag(18, 2, 4, "farm_output")
    for y in (2, 3, 4):
        d.set(18, y, 9, SB)
    d.set(18, 3, 3, AIR)                                   # overflow of the overflow: shot out here
    label(d, 18, 4, 7, "west", ["MIXED CRATES v", "everything", "not sorted", "(4 x 640)"])
    label(d, 18, 4, 4, "west", ["OVERFLOW v", "barrel: empty", "it now and", "then"])
    # ---------------------------------------------------------------- pipes: states + safety check
    connect_pipes(d, pipes)
    allowed = {(2, 2, 8), (18, 2, 4)} | {(x, 4, 8) for x in SLICES} | {(18, 2, z) for z in range(5, 9)}
    for (x, y, z) in pipes:
        for (dx, dy, dz) in DIRS.values():
            n = (x + dx, y + dy, z + dz)
            st = d.get(*n)
            if st != AIR and _is_container(st) and n not in allowed:
                raise RuntimeError(f"storagehub: container {st} at {n} touches pipe {(x, y, z)}")
    # ---------------------------------------------------------------- interior extras
    d.set(2, 4, 7, AIR)                                    # chest lid needs air above
    label(d, 2, 4, 7, "north", ["INPUT v", "put farm", "produce in the", "chest below"])
    d.set(9, 2, 3, "crafting_table")
    d.set(11, 2, 3, "spruce_stairs[facing=north,half=bottom,shape=straight,waterlogged=false]")
    d.guide_book(12, 2, 3, "west", "Farm Storage Hub", [
        "FARM STORAGE HUB\n\nNeeds the QUARK mod (pipes + crates).\n\nCollects the harvest of your farms, "
        "sorts wheat, carrots, potatoes and beetroot into their own crates and stores everything else in "
        "mixed crates.",
        "BRING\n\n41 wheat, 41 carrots, 41 potatoes, 41 beetroot (the filters) and 16 sticks renamed in an "
        "anvil (e.g. \"filter\").\n\nThen: your farm produce.",
        "SETUP\n\n1. Each filter hopper (under the pipe, behind each sign): slot 1 = 41 of its item, slots 2-5 "
        "= one renamed stick each.\n2. Put produce in the input chest (left, inside) or the FARM INLET chest "
        "outside on the left wall.",
        "FARM LINKS\n\nRun your farms' hopper lines, droppers or Quark pipes into the FARM INLET chest or the "
        "hopper under it (west wall). Anything a hopper or pipe pushes in gets sorted.\n\nCrates hold 640 "
        "items each, any mix.",
        "HOW IT WORKS\n\nItems rise in the glass pipe and run along the copper pipe. A pipe always drops an "
        "item DOWN first if the block below takes it: each filter hopper only takes its own item. The rest "
        "falls into the first mixed crate with room.",
        "TIPS\n\n- No redstone next to pipes: power turns a pipe off.\n- Never more than 41 in a filter's "
        "slot 1.\n- Change a filter's item to sort something else.\n- Empty the overflow barrel; when all is "
        "full, items drop out in the corner.",
    ])
    # ---------------------------------------------------------------- approach + entrance guide board
    for z in range(0, Z1):
        for x in (cx - 1, cx, cx + 1):
            d.set(x, 1, z, "gravel")
    for z in range(6, 11):
        d.set(0, 1, z, "gravel")
    d.hut(cx, 1, 0)
    for x in (cx - 2, cx + 2):
        d.set(x, 2, Z1 - 1, FENCE)
        lantern(d, x, 3, Z1 - 1, hanging=False)
    d.sign_board(cx + 2, 4, Z1 - 1, "north", "west", [
        ["FARM STORAGE", "HUB (Quark)", "Sorts + stores", "farm produce"],
        ["BRING: 41 each", "wheat, carrot,", "potato, beet +", "16 named sticks"],
        ["1. Fill each", "filter hopper:", "41 item + 1", "stick per slot"],
        ["2. Produce in:", "chest inside", "(left) or the", "inlet (west)"],
        ["OUTPUT: crates", "at the back +", "mixed crates", "on the right"]], wood="spruce")
    d.farm_test(
        expect={"minecraft:wheat": 40, "minecraft:carrot": 40, "minecraft:potato": 40, "minecraft:beetroot": 40,
                "minecraft:bone": 30, "minecraft:string": 30, "minecraft:egg": 12, "minecraft:cobblestone": 60},
        ticks=5000,
        inputs={**inputs,
                (2, 3, 7): [("minecraft:wheat", 30), ("minecraft:bone", 32), ("minecraft:carrot", 30),
                            ("minecraft:string", 32), ("minecraft:potato", 30), ("minecraft:egg", 16),
                            ("minecraft:beetroot", 30), ("minecraft:cobblestone", 64)],
                (0, 3, 8): [("minecraft:carrot", 12), ("minecraft:wheat", 12), ("minecraft:beetroot", 12),
                            ("minecraft:potato", 12)]})
    return d
