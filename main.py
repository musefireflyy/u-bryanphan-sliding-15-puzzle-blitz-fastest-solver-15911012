"""Exact 15-puzzle solver.

The lower bound is the maximum of two additive pattern-database
heuristics.  Each heuristic partitions the fifteen tiles into three
disjoint groups (six tiles, five tiles plus the blank, and four tiles
plus the blank).  A group table stores, for every placement of its
tiles (and of the blank where included), half of the excess of the
group's exact abstract distance over the group's Manhattan distance;
the excess is always even.  In the blank-included groups, sliding a
tile outside the group costs nothing in the abstraction, while
sliding a group tile costs one, so the three group distances add to
an admissible bound: every real move moves exactly one tile, which
belongs to exactly one group.  The second partition is the transpose
of the first, and the maximum of two admissible bounds is admissible.

Search is A* with buckets indexed by f = g + h and, inside a bucket,
by h (smallest h first, last in first out within one h).  A state is
only ever expanded at its smallest known g, states are never pruned
by any beam or bound, and the answer is the g of the goal state when
it is expanded, so the reported number is the exact minimum number
of moves, proven by the search itself.
"""

import base64
import lzma
import os

# Tile groups of the two partitions.  Group 0 has no blank digit in
# its table index; groups 1 and 2 include the blank position as the
# most significant index digit.
GROUPS_A = ((1, 2, 3, 5, 6, 7), (4, 8, 11, 12, 15), (9, 10, 13, 14))
GROUPS_T = ((1, 2, 5, 6, 9, 10), (11, 12, 13, 14, 15), (3, 4, 7, 8))
GROUP_HAS_BLANK = (False, True, True)

SHIFTS = tuple(4 * p for p in range(16))


def _moves():
    result = []
    for p in range(16):
        row, col = divmod(p, 4)
        neighbours = []
        if row > 0:
            neighbours.append(p - 4)
        if row < 3:
            neighbours.append(p + 4)
        if col > 0:
            neighbours.append(p - 1)
        if col < 3:
            neighbours.append(p + 1)
        result.append(tuple(neighbours))
    return tuple(result)


MOVES = _moves()

# For each blank position, one entry per neighbouring cell:
# (neighbour, neighbour shift, blank-digit pack delta, blank-neighbour).
# The three group index codes of a partition are packed into one
# integer in 24-bit fields; the blank digit of group 1 sits at bit 20
# of its field and that of group 2 at bit 16 of its field, so moving
# the blank adds the same pack delta for both partitions.
MOVE_INFO = tuple(
    tuple(
        (
            nb,
            SHIFTS[nb],
            ((nb - blank) << (24 + 20)) + ((nb - blank) << (48 + 16)),
            blank - nb,
        )
        for nb in MOVES[blank]
    )
    for blank in range(16)
)


def _tile_info():
    info = [None] * 16
    for tile in range(1, 16):
        found = []
        for groups in (GROUPS_A, GROUPS_T):
            for gi, group in enumerate(groups):
                if tile in group:
                    found.append(gi)
                    found.append(4 * group.index(tile))
        info[tile] = tuple(found)
    return tuple(info)


# tile -> (group in A, digit shift in A, group in T, digit shift in T)
TILE_INFO = _tile_info()


def _distance(tile, pos):
    return abs(pos // 4 - (tile - 1) // 4) + abs(pos % 4 - (tile - 1) % 4)


# MD_DELTA[tile][from_cell * 16 + to_cell] is the change in Manhattan
# distance when the tile slides from one cell to the other.
MD_DELTA = (None,) + tuple(
    tuple(
        _distance(tile, to_cell) - _distance(tile, from_cell)
        for from_cell in range(16)
        for to_cell in range(16)
    )
    for tile in range(1, 16)
)

# REV12[x] reverses the three nibbles of x.  Tables for groups 1 and
# 2 are stored with their index digits reversed (least significant
# digit of the code most significant in the stored index), which
# compresses far better; REV12 rebuilds the stored index.
REV12 = tuple(
    ((x & 15) << 8) | (((x >> 4) & 15) << 4) | ((x >> 8) & 15)
    for x in range(4096)
)

TABLES_A = ()
TABLES_T = ()


def load_tables():
    global TABLES_A, TABLES_T
    here = os.path.dirname(os.path.abspath(__file__))
    # table.txt holds six base64 blocks separated by blank lines, one
    # xz stream per group table, in the order A0 A1 A2 T0 T1 T2; each
    # block is wrapped at 4000 characters (finisher re-check, 27 Dec:
    # decoded tables unchanged, all kit examples byte-identical).
    with open(os.path.join(here, "table.txt"), "r", encoding="ascii") as fh:
        blocks = fh.read().strip().split("\n\n")
    tables = tuple(
        lzma.decompress(base64.b64decode(block.replace("\n", "")))
        for block in blocks
    )
    TABLES_A = tables[:3]
    TABLES_T = tables[3:]


def _table_value(table, gi, code):
    if gi == 0:
        return table[code]
    if gi == 1:
        return table[(REV12[code & 4095] << 12) | REV12[code >> 12]]
    return table[
        (REV12[code & 4095] << 8) | (((code >> 12) & 15) << 4) | (code >> 16)
    ]


def _initial(groups, tables, pos, md):
    code_pack = 0
    half_pack = 0
    bound = md
    for gi, group in enumerate(groups):
        code = 0
        for i, tile in enumerate(group):
            code |= pos[tile] << (4 * i)
        if GROUP_HAS_BLANK[gi]:
            code |= pos[0] << (4 * len(group))
        code_pack |= code << (24 * gi)
        half = _table_value(tables[gi], gi, code)
        half_pack |= half << (3 * gi)
        bound += 2 * half
    return code_pack, half_pack, bound


def solve(board):
    blank = board.index(0)
    pos = [0] * 16
    for cell, tile in enumerate(board):
        pos[tile] = cell
    md = 0
    for tile in range(1, 16):
        md += _distance(tile, pos[tile])
    code_a, half_a, bound_a = _initial(GROUPS_A, TABLES_A, pos, md)
    code_t, half_t, bound_t = _initial(GROUPS_T, TABLES_T, pos, md)
    bound = bound_a if bound_a >= bound_t else bound_t
    if bound == 0:
        return 0
    packed = 0
    for cell, tile in enumerate(board):
        packed |= tile << SHIFTS[cell]

    table_a0, table_a1, table_a2 = TABLES_A
    table_t0, table_t1, table_t2 = TABLES_T
    rev12 = REV12
    tile_info = TILE_INFO
    md_delta = MD_DELTA
    move_info = MOVE_INFO

    buckets = [[[] for _ in range(96)] for _ in range(128)]
    buckets[bound][bound].append(
        (packed, blank, md, code_a, half_a, bound_a, code_t, half_t, bound_t)
    )
    best = {packed: 0}
    best_get = best.get
    cur_f = bound
    cur_h = bound
    while cur_f < 128:
        bucket = buckets[cur_f][cur_h] if cur_h < 96 else ()
        if not bucket:
            cur_h += 1
            if cur_h > cur_f or cur_h >= 96:
                cur_f += 1
                cur_h = 0
            continue
        (
            packed,
            blank,
            md,
            code_a,
            half_a,
            bound_a,
            code_t,
            half_t,
            bound_t,
        ) = bucket.pop()
        g = cur_f - cur_h
        if g != best_get(packed):
            continue
        h = cur_h
        if h == 0:
            return g
        next_g = g + 1
        blank_shift = SHIFTS[blank]
        for nb, nb_shift, blank_delta, diff in move_info[blank]:
            tile = (packed >> nb_shift) & 15
            next_packed = packed + (tile << blank_shift) - (tile << nb_shift)
            if best_get(next_packed, 999) <= next_g:
                continue
            gi_a, shift_a, gi_t, shift_t = tile_info[tile]
            dmd = md_delta[tile][nb * 16 + blank]
            next_md = md + dmd

            code = (code_a >> (24 * gi_a)) & 0xFFFFFF
            next_code = code + (diff << shift_a)
            if gi_a == 1:
                next_code += (-diff) << 20
                new_half = table_a1[
                    (rev12[next_code & 4095] << 12) | rev12[next_code >> 12]
                ]
            elif gi_a == 2:
                next_code += (-diff) << 16
                new_half = table_a2[
                    (rev12[next_code & 4095] << 8)
                    | (((next_code >> 12) & 15) << 4)
                    | (next_code >> 16)
                ]
            else:
                new_half = table_a0[next_code]
            next_code_a = code_a + blank_delta + ((diff << shift_a) << (24 * gi_a))
            old_half = (half_a >> (3 * gi_a)) & 7
            next_half_a = half_a + ((new_half - old_half) << (3 * gi_a))
            next_bound_a = bound_a + dmd + 2 * (new_half - old_half)

            code = (code_t >> (24 * gi_t)) & 0xFFFFFF
            next_code = code + (diff << shift_t)
            if gi_t == 1:
                next_code += (-diff) << 20
                new_half = table_t1[
                    (rev12[next_code & 4095] << 12) | rev12[next_code >> 12]
                ]
            elif gi_t == 2:
                next_code += (-diff) << 16
                new_half = table_t2[
                    (rev12[next_code & 4095] << 8)
                    | (((next_code >> 12) & 15) << 4)
                    | (next_code >> 16)
                ]
            else:
                new_half = table_t0[next_code]
            next_code_t = code_t + blank_delta + ((diff << shift_t) << (24 * gi_t))
            old_half = (half_t >> (3 * gi_t)) & 7
            next_half_t = half_t + ((new_half - old_half) << (3 * gi_t))
            next_bound_t = bound_t + dmd + 2 * (new_half - old_half)

            next_h = next_bound_a if next_bound_a >= next_bound_t else next_bound_t
            best[next_packed] = next_g
            next_f = next_g + next_h
            buckets[next_f][next_h].append(
                (
                    next_packed,
                    nb,
                    next_md,
                    next_code_a,
                    next_half_a,
                    next_bound_a,
                    next_code_t,
                    next_half_t,
                    next_bound_t,
                )
            )
            if next_f == cur_f and next_h < cur_h:
                cur_h = next_h
    return -1


def main():
    load_tables()
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(output_dir, exist_ok=True)
    for name in sorted(os.listdir(input_dir)):
        if not name.endswith(".in"):
            continue
        with open(os.path.join(input_dir, name), "r", encoding="ascii") as fh:
            numbers = [int(word) for word in fh.read().split()]
        answers = []
        for start in range(0, len(numbers) - 15, 16):
            answers.append(str(solve(numbers[start : start + 16])))
        out_name = name[:-3] + ".out"
        with open(os.path.join(output_dir, out_name), "w", encoding="ascii") as fh:
            fh.write("\n".join(answers))
            if answers:
                fh.write("\n")


if __name__ == "__main__":
    main()
