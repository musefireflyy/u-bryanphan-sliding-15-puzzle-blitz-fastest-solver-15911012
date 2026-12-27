# Sliding 15 Puzzle

Exact minimum-move solver for the 15-puzzle, built for the make.fun
bounty "Sliding 15-Puzzle Blitz: Fastest Solver". It reads every board
in the input file and writes the exact minimum number of moves for
each board, one per line, in the same order.

The search is A* guided by the maximum of two additive pattern
database heuristics (disjoint tile groups of six, five-plus-blank and
four-plus-blank tiles, in two transposed partitions). The group
tables are kept in `table.txt` as base64 xz text and unpacked once
per run. No board is answered from a bound alone: every answer is the
depth at which the exact search expands the goal state.

[![make.fun bounty](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![rank](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/musefireflyy/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/rank.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
[![reward](https://make.fun/badge/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/musefireflyy/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012/reward.svg)](https://make.fun/bounty/u-bryanphan-sliding-15-puzzle-blitz-fastest-solver-15911012)
