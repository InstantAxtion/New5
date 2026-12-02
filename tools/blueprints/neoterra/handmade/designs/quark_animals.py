"""
Farmworks Quark animal farms (decorations/animalfarms/, pack "FarmworksQuark"): automatic breeding with Quark's
FEEDING TROUGH. Everything runs by itself once the player has brought the first animals and filled the food chest.

Quark mechanics used (checked in Quark 4.1-489, decompiled org.violetmoon.quark.content.automation /
content.building):
  * quark:feeding_trough - a 9-slot container (a hopper can fill it). An adult animal (age 0, able to fall in love)
    within 10 blocks that is tempted by an item in it walks up to it, eats when its feet are within
    0.5 + 1.8 x its width of the trough centre (cow ~2.1 blocks, chicken ~1.2), and falls in love with chance 1/3
    (30 ticks between bites). Breeding then is plain vanilla (the two in-love animals meet, a baby is born, the
    parents rest 5 minutes). It needs a LINE OF SIGHT from the animal's eyes to the trough's inside: nothing may sit
    on top of the trough, so it is fed from the SIDE by a hopper with the food chest on top of that hopper.
    For animals the trough is a 1.5-block-high obstacle (they cannot jump over it). It stops love mode when more
    than 32 animals are within 10 blocks (natural cap). Babies are never fed.
  * quark:grate - a thin plate. Items fall straight through (no collision for items), animals (not on a grate,
    not leashed) see a wall-high barrier; flowing water cannot enter it (only source water/lava can log it).
    Used in the cow farm as the item drain at the end of the calf crawlspace.
  * quark:iron_rod (facing=up) - used only as a block here (no pistons): a rod is 0.25 wide in the middle of its
    cell, so a floor of rods carries every animal wider than 0.75 (adult cow / pig 0.9) while a baby (0.45) slips
    between them. That is how the cow and pig farms separate the babies without relying on mob AI (bred babies
    with no player within 32 blocks stop wandering - the in-game test showed it).

Vanilla parts (1.21.1): dispensers with shears, hopper floors, a torch + 2 repeater clock (period 36 ticks, as in
the Farmworks chicken cooker), lava over a bottom slab (a baby fits under it, a grown animal reaches into it and
cooks), 1-high crawlspaces (a grown cow's eyes end up inside the solid ceiling: it suffocates).
Block-state conventions: hopper facing = output side; dispenser facing = side it shoots into; repeater facing =
the side its INPUT comes from; wall torch / wall sign facing = away from the block it hangs on.
Fluids: only water / lava SOURCES are placed. Cells described as "flow" are air in the blueprint and fill with
flowing water in game.
"""
from hm import Design, design, AIR
from designs.farms_animals import (barn, approach, board, label, guide, lantern, logb, stair, slab, chest, hopper,
                                   dispenser)

SB = "stone_bricks"
CB = "cobblestone"
GL = "glass"
PL = "spruce_planks"
WATER = "water[level=0]"
LAVA = "lava[level=0]"
TROUGH = "quark:feeding_trough[full=false]"
GRATE = "quark:grate[lavalogged=false,waterlogged=false]"
GRASS = "grass_block[snowy=false]"
DUSTX = "redstone_wire[east=side,north=none,power=0,south=none,west=side]"
DUST = "redstone_wire[east=side,north=side,power=0,south=side,west=side]"


def top_slab(b):
    return f"{b}_slab[type=top,waterlogged=false]"


def stairs_north(d, xs, z_low, y_top, deck_z):
    """Spruce stairs climbing NORTH: (x,2,z_low) ... (x,y_top,z_low-(y_top-2)), planks under every step, then a
    deck of planks at y_top north of the last step down to deck_z."""
    for i, y in enumerate(range(2, y_top + 1)):
        z = z_low - i
        for x in xs:
            for yy in range(2, y):
                d.set(x, yy, z, PL)
            d.set(x, y, z, stair("spruce", "north"))
    for x in xs:
        for z in range(deck_z, z_low - (y_top - 2)):
            d.set(x, y_top, z, PL)


def beams(d, xs, Z1, Z2, top):
    for x in xs:
        for z in range(Z1 + 1, Z2):
            d.set(x, top, z, logb("z"))


# ================================================================================================ the barn shell
FENCE = "spruce_fence[east=false,north=false,south=false,waterlogged=false,west=false]"


def _shell(d, kind):
    """Barn, raised pen with the trough on its west wall, gallery with stairs (shared by cows, pigs, chickens).

    PEN (adults, feet y7, floor y6): x6..9, z8..10, glass walls 3 high (x5, x10, z7, z11).
    TROUGH (5,7,9) in the west wall, fed from the SIDE by the hopper (4,7,9) under the FOOD chest (4,8,9); the cell
    above the trough stays open (the animals must see into it), the glass above that closes the pen.
    DOOR (5,7,10) to lead the animals in from the GALLERY (stone floor y6, x4 / planks x2..3) reached by the stairs
    on the west side."""
    X1, Z1, X2, Z2, top = 1, 2, 15, 14, 11
    barn(d, X1, Z1, X2, Z2, top, 8, windows=[(3, Z1), (5, Z1), (X2, 5), (X2, 11)])
    d.fill(5, 2, 5, 12, 6, 11, SB)
    d.fill(5, 7, 5, 10, 8, 5, SB)
    for x in range(5, 11):
        for z in range(6, 12):
            for y in (7, 8, 9):
                edge = x in (5, 10) or z in (6, 11)
                d.set(x, y, z, GL if edge else AIR)
    for x in range(5, 11):
        d.set(x, 7, 7, GL)
        d.set(x, 8, 7, GL)
        d.set(x, 9, 7, GL)
    d.set(5, 7, 9, TROUGH)
    d.set(4, 7, 9, hopper("east"))
    d.set(4, 8, 9, chest("west"))
    d.set(5, 8, 9, AIR)
    d.door(5, 7, 10, "west", "spruce")
    stairs_north(d, (2, 3), 13, 6, 5)
    d.fill(4, 6, 5, 4, 6, 11, "polished_andesite")
    d.set(4, 7, 5, FENCE)
    d.set(4, 7, 11, FENCE)
    lantern(d, 4, 8, 5, hanging=False)
    d.set(14, 2, 12, "barrel[facing=up,open=false]")
    d.set(14, 2, 13, "hay_block[axis=y]")
    d.set(14, 2, 3, "crafting_table")
    beams(d, (4, 13), Z1, Z2, top)
    for (x, z) in ((7, 3), (13, 8), (13, 12), (8, 13)):
        lantern(d, x, top - 1, z)
    return Z1


ROD = "quark:iron_rod[connected=false,facing=up]"


def _rod_floor(d):
    """The pen floor (y6) is a grid of vertical Quark iron rods, one in the middle of every cell (0.25 wide, gaps of
    0.75 between neighbouring rods). An adult cow / pig (0.9 wide) always overlaps a rod top and stands on the rods;
    a calf / piglet (0.45 wide) is supported only while it happens to overlap one - one step, a push from an adult
    or the parent moving off, and it drops between the rods. Separation without any AI: babies are born at the
    parent's position and fall out of the pen by themselves."""
    for x in range(6, 10):
        for z in range(8, 11):
            d.set(x, 6, z, ROD)
            d.set(x, 5, z, AIR)


def _cow_machine(d):
    """COWS: calves fall from the rod floor into a WATER CHANNEL (y5, floor y4) under the pen. SOURCES at the south
    end (z13, under stone), flowing north (levels 1..7: z12..6) under the pen (z10..8) and on into the CRAWLSPACE
    z7..6 - 1 block high, solid stone ceiling (y6). The channel is long so that the water is shallow (<= 0.33)
    where the calves reach the crawlspace: in deeper water they would swim up and bob against its ceiling. The
    water carries every calf (no AI needed) to the north end. When a calf grows up there the grown cow's eyes end up
    inside the stone ceiling: it suffocates. Beef and leather float north into the GRATES at z5 (y5 and y4: items
    fall through, animals and flowing water cannot pass) onto the hoppers (x,3,5) -> (10,3,5) -> (11,3,5) ->
    (11,3,4) down -> chest (11,2,4)."""
    d.fill(5, 2, 4, 12, 6, 4, SB)
    d.fill(5, 2, 12, 12, 6, 13, SB)
    _rod_floor(d)
    for x in range(6, 10):
        d.set(x, 5, 13, WATER)                            # sources; z12..6: flow
        for z in range(6, 13):
            if z not in (8, 9, 10):
                d.set(x, 5, z, AIR)
        d.set(x, 5, 5, GRATE)
        d.set(x, 4, 5, GRATE)
        d.set(x, 3, 5, hopper("east"))
    for z in range(6, 13):
        d.set(5, 5, z, GL)
        d.set(10, 5, z, GL)
    d.set(10, 3, 5, hopper("east"))
    d.set(11, 3, 5, hopper("north"))
    d.set(11, 3, 4, hopper("down"))
    d.set(11, 2, 4, chest("north"))
    d.tag(11, 2, 4, "farm_output")


def _pig_machine(d):
    """PIGS: piglets fall from the rod floor into a WATER ROOM under the pen (y5, x6..9, z8..10, floor y4, 1 block
    high: a grown pig fits). Water SOURCES under the gallery (x4, z8..10) flow east (x5..9: flow, only 0.33 deep at
    x9 so that piglets walk instead of swimming) and push every pig - no
    AI needed - against the east side x10, where each cell is a bottom slab half a block higher (y5):
      z8, z10 - CRAWL cells under solid stone (y6): 0.5 high. A piglet (0.45) is pushed / swims up onto the slab;
                a grown pig does not fit. A piglet that grows up there has its eyes in the stone and suffocates
                -> porkchops (raw).
      z9      - LAVA BLADE: lava source (10,6,9) over the slab (lava cannot flow into a slab; glass above, stone and
                the solid iron rods around it; the water only touches it diagonally). A piglet fits under it; a
                grown pig left in the water room is pushed into it and burns -> cooked porkchops (some burn).
    A pig drops one item stack: the hopper under its slab (10,4,z) takes it the same tick; drops in the water float
    east onto the hopper floor (9,4,z). All -> (10,3,z) -> (10,3,9) -> (11,3,9) -> (12,3,9) down -> chest
    (12,2,9)."""
    _rod_floor(d)
    d.set(3, 5, 8, SB)                                      # (3,5,9) planks, (3,5,10) a stair: both hold water
    for z in range(8, 11):
        d.set(4, 4, z, SB)
    d.set(4, 5, 7, SB)
    d.set(4, 5, 11, SB)
    for z in range(8, 11):
        d.set(4, 5, z, WATER)                               # sources under the gallery; x5..9: flow
        d.set(5, 5, z, AIR)
        d.set(9, 4, z, hopper("east"))
        d.set(10, 5, z, slab("stone_brick"))
        d.set(10, 6, z, LAVA if z == 9 else SB)
        d.set(10, 4, z, hopper("down"))
        d.set(10, 3, z, hopper("south" if z == 8 else "north" if z == 10 else "east"))
        d.set(11, 5, z, GL)
    d.set(11, 3, 9, hopper("east"))
    d.set(12, 3, 9, hopper("down"))
    d.set(12, 2, 9, chest("east"))
    d.tag(12, 2, 9, "farm_output")


def _eggcooker(d):
    """CHICKENS: the pen floor is 12 hoppers that catch every egg. Rows z8/z9 -> (9,6,8) down (9,5..3,8) ->
    (9..11,2,8) -> EGG chest (12,2,8). Row z10 (the third of the eggs) -> (6,6,10) -> (6,5,10) -> the DISPENSER
    (6,4,10) facing west, which throws them into the cooker chamber (5,4,10): bottom slab, LAVA source (5,5,10)
    right above it, solid all round. 1 egg in 8 hatches; the chick lives under the lava, the grown chicken reaches
    into it and dies on fire -> cooked chicken + feathers. A HOPPER MINECART on the rail (5,3,10) under the slab
    pulls the drops (one per tick; some still burn), the hopper (5,2,10) under the rail -> chest (5,2,9).
    Clock (as in the Farmworks chicken cooker, period 36 ticks): redstone torch (8,4,10) on the block B (7,4,10) ->
    dust (8,4,9) -> repeater (8,4,8) -> dust (8,4,7), (7,4,7), (7,4,8) -> repeater (7,4,9) -> back into B; B powers
    the dispenser next to it every 1.8 s. The bred chicks stay in the pen and become new laying hens."""
    for z in (8, 9):
        for x in range(6, 9):
            d.set(x, 6, z, hopper("east"))
    d.set(9, 6, 9, hopper("north"))
    for y in (6, 5, 4, 3):
        d.set(9, y, 8, hopper("down"))
    for x in (9, 10, 11):
        d.set(x, 2, 8, hopper("east"))
    d.set(12, 2, 8, chest("east"))
    d.tag(12, 2, 8, "farm_output")
    for x in range(7, 10):
        d.set(x, 6, 10, hopper("west"))
    d.set(6, 6, 10, hopper("down"))
    d.set(6, 5, 10, hopper("down"))
    d.set(6, 4, 10, dispenser("west"))
    d.set(5, 4, 10, slab("stone_brick"))
    d.set(5, 5, 10, LAVA)
    d.set(5, 3, 10, "rail[shape=north_south,waterlogged=false]")
    d.set(5, 2, 10, hopper("north"))
    d.set(5, 2, 9, chest("west"))
    d.tag(5, 2, 9, "farm_output")
    for y in (4, 5):
        d.set(4, y, 10, SB)
    d.set(4, 3, 10, AIR)                                    # opening to put the hopper minecart on the rail
    d.set(4, 2, 10, AIR)
    d.set(4, 4, 11, SB)
    d.set(4, 5, 11, SB)
    d.set(4, 4, 9, GL)                                       # window into the cooker
    d.set(5, 4, 9, GL)
    # clock
    d.set(7, 4, 10, SB)
    d.set(8, 4, 10, "redstone_wall_torch[facing=east,lit=true]")
    d.set(8, 5, 10, GL)
    d.set(8, 4, 9, DUST)
    d.set(8, 4, 8, "repeater[delay=4,facing=south,locked=false,powered=false]")
    d.set(8, 4, 7, DUST)
    d.set(7, 4, 7, DUST)
    d.set(7, 4, 8, DUST)
    d.set(7, 4, 9, "repeater[delay=4,facing=north,locked=false,powered=false]")


def _farm(pack, rel, kind):
    d = Design(pack, rel, size=(17, 19, 16), gy=1, paving="grass_block")
    Z1 = _shell(d, kind)
    chick, cow = kind == "chicken", kind == "cow"
    if chick:
        _eggcooker(d)
    elif cow:
        _cow_machine(d)
    else:
        _pig_machine(d)
    food = {"chicken": "seeds", "pig": "carrots", "cow": "wheat"}[kind]
    animal = {"chicken": "chickens", "pig": "pigs", "cow": "cows"}[kind]
    name = f"AUTO {animal.upper()}"
    makes = {"chicken": ["Makes: eggs,", "cooked chicken"], "pig": ["Makes: cooked", "porkchops"],
             "cow": ["Makes: beef,", "leather"]}[kind]
    cart = kind == "chicken"
    approach(d, 8, Z1, [
        [name, "Quark trough"] + makes,
        ["BRING:", f"2+ {animal}", food, "1 hopper cart" if cart else "(needs Quark)"],
        ["SETUP:", "1. Up the west", "stairs, lead", f"{animal} in"],
        [f"2. {food.capitalize()} in", "the FOOD chest"] + (["3. Hopper cart", "on its rail"] if cart else
                                                           ["Then it runs", "by itself"]),
        ["OUTPUT:", "Chests in the", "machine, see", "the signs"]])
    label(d, 4, 9, 9, "west", ["FOOD:", {"chicken": "wheat seeds", "pig": "carrots or", "cow": "wheat"}[kind],
                               "potatoes" if kind == "pig" else "", "(fills trough)"])
    label(d, 4, 9, 10, "west", [f"{animal.upper()} IN", "through door,", "close it", ""])
    meat = {"chicken": "cooked chicken", "pig": "cooked pork", "cow": "beef, leather"}[kind]
    if chick:
        label(d, 4, 3, 9, "west", ["OUTPUT:", "cooked chicken", "(chest below)", ""])
        d.set(4, 2, 12, SB)
        d.set(4, 3, 12, SB)
        label(d, 4, 3, 11, "north", ["HOPPER CART:", "on the rail in", "the hole by", "the chest"])
        label(d, 13, 3, 8, "east", ["OUTPUT:", "eggs", "(chest below)", ""])
    elif cow:
        label(d, 12, 3, 3, "north", ["OUTPUT:", "beef, leather", "(chest to the", "left, below)"])
    else:
        label(d, 13, 3, 10, "east", ["OUTPUT:", meat, "(chest to the", "right, low)"])
        label(d, 13, 4, 8, "east", ["Piglets grow up", "in the low", "stalls behind", "the glass"])
    if chick:
        how = ["HOW IT WORKS\nChickens eat at the trough and breed: the flock grows (up to 32). The pen floor is "
               "hoppers: two rows of eggs go to the egg chest, one row to a dispenser under the pen.",
               "A clock fires the dispenser: eggs fly into a chamber with lava above a slab. A chick fits under "
               "the lava; grown, it reaches in and cooks. The hopper cart under the slab pulls the drops."]
    elif cow:
        how = ["HOW IT WORKS\nCows eat at the trough and breed. The pen floor is iron rods: a cow always stands "
               "on a rod, a calf slips between them and falls into the water channel below.",
               "The water carries the calves into a crawlspace 1 block high. A grown cow has no room there and "
               "dies. Beef and leather float to the grates at the end and fall through into the hoppers."]
    else:
        how = ["HOW IT WORKS\nPigs eat at the trough and breed. The pen floor is iron rods: a pig always stands "
               "on a rod, a piglet slips between them and falls into the water room below.",
               "The shallow water pushes every grown pig into the lava block on the east side: it burns and drops "
               "cooked porkchops. Piglets fit under the lava; the low stalls beside it kill the odd one that "
               "grows up inside (raw). Hoppers take the meat."]
    guide(d, 14, 2, 5, "west", f"{name.title()} Guide", [
        f"{name}\n\nNeeds the Quark mod (feeding trough).\nMakes {meat}" +
        (" and eggs" if chick else "") + ", fully automatic. A baby needs 20 minutes to grow up.",
        f"BRING\n- 2 or more {animal} (4 is good)\n- {food} for the FOOD chest" + ("\n- 1 hopper minecart"
                                                                                  if cart else ""),
        "SETUP\n1. Take the west stairs up to the gallery, lead the animals through the door into the pen, "
        f"close the door.\n2. {food.capitalize()} into the FOOD chest." +
        ("\n3. Put the hopper minecart on the rail in the hole (sign)." if cart else ""),
    ] + how + [
        ("TIPS\n- The builder places the water: check it flows north under the pen.\n- A calf that grows up "
         "under the rods survives: kill it by hand.\n- Keep the chunk loaded; stay within 32 blocks." if cow else
         "TIPS\n- The builder places the lava: check it is there.\n- Never remove the slab under the lava.\n"
         "- Some drops burn.\n- Keep the chunk loaded; stay within 32 blocks.")])
    mob = f"minecraft:{kind}"
    seed = {"chicken": "minecraft:wheat_seeds", "pig": "minecraft:carrot", "cow": "minecraft:wheat"}[kind]
    if chick:
        # the hens lay eggs on the hopper floor; 48 eggs in the dispenser's hopper stand for the eggs the flock
        # has laid before (a hen lays one every 5-10 minutes, too slow for the test)
        d.farm_test(expect={"minecraft:egg": 4, "minecraft:cooked_chicken": 1}, ticks=26000,
                    inputs={(4, 8, 9): [(seed, 64)], (6, 5, 10): [("minecraft:egg", 48)]},
                    spawns=[(mob, 7, 7, 9, 4), (mob, 8, 7, 9, 2, True),
                            ("minecraft:hopper_minecart", 5, 3, 10, 1)], entities=[(mob, 8)])
    elif cow:
        d.farm_test(expect={"minecraft:beef": 4, "minecraft:leather": 1}, ticks=30000,
                    inputs={(4, 8, 9): [(seed, 64)]},
                    spawns=[(mob, 7, 7, 9, 4), (mob, 8, 7, 9, 3, True)], entities=[(mob, 7)])
    else:
        d.farm_test(expect={"minecraft:cooked_porkchop": 3}, ticks=30000,
                    inputs={(4, 8, 9): [(seed, 64)]},
                    spawns=[(mob, 7, 7, 9, 4), (mob, 8, 7, 9, 3, True)], entities=[(mob, 7)])
    return d


@design("autocows")
def autocows(pack, rel, L):
    """Automatic cow farm (raw beef + leather): Quark trough breeding, iron-rod pen floor (calves fall through),
    water channel into the 1-high suffocation crawlspace, Quark grates as the item drain. See _shell,
    _rod_floor and _cow_machine."""
    return _farm(pack, rel, "cow")


@design("autochickens")
def autochickens(pack, rel, L):
    """Automatic chickens: Quark trough breeding grows the laying flock, eggs on the hopper floor, a third of them
    go to the egg-dispenser lava cooker. See _shell and _eggcooker."""
    return _farm(pack, rel, "chicken")


@design("autopigs")
def autopigs(pack, rel, L):
    """Automatic pigs (cooked porkchops, a few raw): Quark trough breeding, iron-rod pen floor (piglets fall
    through), a water room pushes them into 0.5-high suffocation stalls / one lava blade. See _shell, _rod_floor
    and _pig_machine."""
    return _farm(pack, rel, "pig")


# ================================================================================================ sheep
@design("autosheep")
def autosheep(pack, rel, L):
    """Automatic sheep farm: trough breeding on a grass pen, a shearing lane with 7 ceiling dispensers on a clock.

    PEN (feet y4, floor y3): x5..11, z5..11 inside glass walls, glass ceiling y6. Floor: grass rows z5-6 and
    z10-11 (the sheep eat there: wool grows back, lambs grow up), a HOPPER strip z7..9 in the middle.
    Over the middle row z8 seven DISPENSERS with shears in the ceiling (x5..11, y6) face down: each shoots into the
    cell above the lane (y5), so every sheep standing on the strip (its body over row z8) is sheared when the
    clock fires. The wool lands on the hopper strip: z7 / z9 hoppers -> z8 hoppers -> west -> (4,3,8) down ->
    chest (4,2,8). Sheep wander all over the pen, so every sheep (old and new) crosses the lane again and again.
    CLOCK on the roof deck (y7): redstone torch (13,7,8) on the block (14,7,8) -> dust (13,7,9) -> repeater
    (13,7,10) -> dust (13..14,7,11), (14,7,10) -> repeater (14,7,9) -> back into the block (both repeaters 4 ticks:
    period 36 ticks, the torch never burns out). The torch also feeds the dust line (12..5,7,8) on top of the
    dispensers: they fire every 1.8 s.
    TROUGH (4,4,6) in the west wall, fed from the side by the hopper (3,4,6) under the FOOD chest (3,5,6).
    The trough stops breeding at 32 animals around it (Quark's cap), so the flock stops growing by itself."""
    d = Design(pack, rel, size=(17, 17, 17), gy=1, paving="grass_block")
    X1, Z1, X2, Z2, top = 1, 2, 15, 15, 9
    cx = 8
    barn(d, X1, Z1, X2, Z2, top, cx, windows=[(3, Z1), (5, Z1), (X1, 10), (X2, 4), (X1, 13), (X2, 13)])
    d.fill(4, 2, 4, 12, 2, 12, SB)
    for x in range(4, 13):
        for z in range(4, 13):
            edge = x in (4, 12) or z in (4, 12)
            d.set(x, 3, z, SB if edge else (hopper("south") if z == 7 else hopper("north") if z == 9 else
                                             hopper("west") if z == 8 else GRASS))
            for y in (4, 5):
                d.set(x, y, z, GL if edge else AIR)
            d.set(x, 6, z, SB if edge else GL)
    for x in range(5, 12):
        d.set(x, 6, 8, dispenser("down"))
        d.set(x, 7, 8, DUSTX)
    d.set(12, 7, 8, DUSTX)
    d.set(4, 3, 8, hopper("down"))
    d.set(4, 2, 8, chest("west"))
    d.tag(4, 2, 8, "farm_output")
    # clock on the roof deck
    d.fill(13, 6, 7, 14, 6, 12, SB)
    for z in (7, 12):
        for x in (13, 14):
            for y in range(2, 6):
                d.set(x, y, z, logb("y"))
    d.set(14, 7, 8, SB)
    d.set(13, 7, 8, "redstone_wall_torch[facing=west,lit=true]")
    d.set(13, 7, 9, DUST)
    d.set(13, 7, 10, "repeater[delay=4,facing=north,locked=false,powered=false]")
    d.set(13, 7, 11, DUST)
    d.set(14, 7, 11, DUST)
    d.set(14, 7, 10, DUST)
    d.set(14, 7, 9, "repeater[delay=4,facing=south,locked=false,powered=false]")
    for (x, z) in ((6, 6), (10, 6), (6, 10), (10, 10), (8, 5), (8, 11)):
        lantern(d, x, 7, z, hanging=False)
    # trough + food
    d.set(4, 4, 6, TROUGH)
    d.set(4, 5, 6, AIR)
    d.set(3, 4, 6, hopper("east"))
    d.set(3, 5, 6, chest("west"))
    d.set(3, 3, 6, SB)
    d.set(3, 2, 6, SB)
    # door (south) with two steps from the back aisle
    d.door(8, 4, 12, "south", "spruce")
    d.set(8, 2, 13, PL)
    d.set(8, 3, 13, stair("spruce", "north"))
    d.set(8, 2, 14, stair("spruce", "north"))
    # aisle bits
    d.set(14, 2, 3, "crafting_table")
    d.set(2, 2, 14, "hay_block[axis=y]")
    d.set(3, 2, 14, "barrel[facing=up,open=false]")
    beams(d, (5, 11), Z1, Z2, top)
    for (x, z) in ((8, 3), (2, 8), (14, 4), (8, 14)):
        lantern(d, x, top - 1, z)
    approach(d, cx, Z1, [
        ["AUTO SHEEP", "Quark trough", "Makes: wool", "(sheep colour)"],
        ["BRING:", "2+ sheep", "wheat", "7 shears"],
        ["SETUP:", "1. Lead sheep", "in (back door)", "2. Wheat: FOOD"],
        ["3. Shears into", "the 7 ceiling", "dispensers over", "the hopper lane"],
        ["OUTPUT:", "Chest at the", "west side, by", "the pen"]])
    label(d, 3, 5, 5, "west", ["FOOD: wheat", "Chest to the", "right: fills", "the trough"])
    label(d, 3, 3, 7, "west", ["OUTPUT:", "wool", "(chest to the", "right, below)"])
    label(d, 7, 5, 13, "south", ["SHEEP IN HERE", "Lead them in,", "close door", ""])
    label(d, 6, 5, 5, "south", ["SHEARS: 1+ in", "each ceiling", "dispenser over", "the middle row"])
    guide(d, 13, 2, 4, "west", "Auto Sheep Guide", [
        "AUTO SHEEP\n\nNeeds the Quark mod (feeding trough).\nMakes wool, fully automatic: sheep breed at "
        "the trough, the lambs grow up on the grass and every sheep is sheared when it crosses the lane.",
        "BRING\n- 2 or more sheep (the colours mix in the lambs)\n- wheat for the FOOD chest\n- 7 shears "
        "(or more: a dispenser holds 9)",
        "SETUP\n1. Lead the sheep in through the back door (steps), close it.\n2. Wheat into the FOOD chest "
        "on the west wall.\n3. Inside the pen: put shears into the 7 dispensers in the ceiling.",
        "HOW IT WORKS\nA clock on the roof fires the dispensers every 2 s. A sheep with wool under one is "
        "sheared; the wool falls on the hopper lane and goes to the chest. Eating grass grows the wool back.",
        "TIPS\n- Refill shears now and then.\n- Keep the lanterns: grass only grows back in the light.\n- "
        "Breeding stops at 32 sheep.\n- Keep the chunk loaded."])
    d.farm_test(expect={"minecraft:white_wool": 6}, ticks=12000,
                inputs=dict([((3, 5, 6), [("minecraft:wheat", 64)])] +
                            [((x, 6, 8), [("minecraft:shears", 1)]) for x in range(5, 12)]),
                spawns=[("minecraft:sheep", 8, 4, 6, 4), ("minecraft:sheep", 8, 4, 10, 2, True)],
                entities=[("minecraft:sheep", 8)])
    return d
