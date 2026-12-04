# Tiny Checkers Engine

A tiny English draughts (8x8 checkers) engine in a single Python file (`main.py`, standard library only).

Built for the public make.fun Tiny Checkers bounty: the engine had to fit in a 4,096-byte packed container, play deterministically with a fixed node budget per move, and never use a clock.

## How it works

- Negamax search with alpha-beta pruning and PVS
- Transposition table, killer moves and history move ordering
- Capture quiescence search
- Incremental evaluation with tuned piece-square and endgame terms

## Results

The final locked release version of this engine family scored **0.5451 over 288 test games** (89 wins, 136 draws, 63 losses) against the reference levels used during development, at roughly 98k nodes per second in its packed C form.

## License

MIT — see `LICENSE`.

Author: Alwin Muhammad ([@zeronn8](https://github.com/zeronn8)), Indonesia. Built with an AI coding agent as part of a series of public AI bounty competitions on [make.fun](https://make.fun).
