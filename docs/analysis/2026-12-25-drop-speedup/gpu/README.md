# GPU speed test of our own drop solver core (2026-12-25)

`python gpu_bench.py cuda:0` (needs `warp-lang==1.20.1 numpy scipy`). RTX 4090, driver 621.40, second of two runs:

| Test | Result |
|---|---|
| Same small yielding plate, GPU against CPU double | 2e-16 (double), 1.4e-7 (single), relative |
| 1.11 M TET10, 1.58 M nodes, single | 1.37-1.42 ms per step |
| Same, elements in random order | 1.53-1.89 ms |
| Same, double | 8.9-9.3 ms |
| Contact, 407,012 surface nodes, 199,712 touching | force 0.34 ms, search 1.6 ms, 0.42 ms per step with a search every 20 steps |

OpenCourant on 16 cores needs 292 ms per step for the whole flat-pack drop (b5a0ab8, board side), 119 ms of it for elements.
Not a like-for-like race: one regular plate, one material, one contact pair. No board shell, ties, foam, screws, damping or failure.

The contact figures come from a changed copy of the script that warms the card up first and takes medians over 7 rounds.
The version here can report a contact time that is too low, because the card is still at its idle clock.
