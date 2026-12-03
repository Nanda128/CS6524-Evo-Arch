"""The Santa Fe ant trail (Koza, 1992).

An ant starts in the top-left corner of a 32 x 32 toroidal grid, facing east, and
must eat the 89 food pellets of the Santa Fe trail. Its program is repeated from the
top until it has used up the time-step limit (each ``move``, ``left`` and ``right``
costs one step) or has eaten all the food.

Fitness = food left uneaten (89 - eaten), so 0 is a perfect ant.
The step limit is 400 by default (Koza, 1992), as on slide 10; Langdon and Poli
(1998) and some GE papers use 600, which is available through the config.
"""

from __future__ import annotations

import re
from pathlib import Path

from ge_init.problems.base_problem import DATA_DIRECTORY, GRAMMAR_DIRECTORY, Problem

# Directions in clockwise order: east, south, west, north, as (row change, column change).
DIRECTION_STEPS = [(0, 1), (1, 0), (0, -1), (-1, 0)]
FACING_EAST = 0

PROGRAM_TOKEN_PATTERN = re.compile(r"if_food_ahead\(|move\(\)|left\(\)|right\(\)|,|\)")


def load_trail(trail_path: Path) -> tuple[frozenset[tuple[int, int]], int, int]:
    """Read a trail file: '#' is food, anything else is an empty cell."""
    rows = [line.rstrip("\n") for line in trail_path.read_text().splitlines() if line.strip()]
    food_cells = frozenset(
        (row_index, column_index)
        for row_index, row in enumerate(rows)
        for column_index, cell in enumerate(row)
        if cell == "#"
    )
    return food_cells, len(rows), len(rows[0])


def parse_ant_program(phenotype: str):
    """Turn program text into a nested list.

    The result is a list of instructions; each instruction is either the string
    'move', 'left' or 'right', or a tuple ('if', instructions_if_food, instructions_otherwise).
    """
    tokens = PROGRAM_TOKEN_PATTERN.findall(phenotype)
    position = 0

    def parse_sequence_until(stop_tokens: set[str]) -> list:
        nonlocal position
        instructions = []
        while position < len(tokens) and tokens[position] not in stop_tokens:
            token = tokens[position]
            position += 1
            if token == "if_food_ahead(":
                branch_if_food = parse_sequence_until({","})
                position += 1  # skip ','
                branch_otherwise = parse_sequence_until({")"})
                position += 1  # skip ')'
                instructions.append(("if", branch_if_food, branch_otherwise))
            else:
                instructions.append(token[:-2])  # 'move()' -> 'move'
        return instructions

    return parse_sequence_until(set())


class AntSimulation:
    """The state of one ant walking one trail."""

    def __init__(self, food_cells, grid_rows: int, grid_columns: int, step_limit: int):
        self.remaining_food = set(food_cells)
        self.grid_rows = grid_rows
        self.grid_columns = grid_columns
        self.steps_left = step_limit
        self.row, self.column, self.facing = 0, 0, FACING_EAST
        self.food_eaten = 0

    def cell_ahead(self) -> tuple[int, int]:
        row_step, column_step = DIRECTION_STEPS[self.facing]
        return (self.row + row_step) % self.grid_rows, (self.column + column_step) % self.grid_columns

    def is_finished(self) -> bool:
        return self.steps_left <= 0 or not self.remaining_food

    def perform(self, action: str) -> None:
        if self.is_finished():
            return
        self.steps_left -= 1
        if action == "left":
            self.facing = (self.facing - 1) % 4
        elif action == "right":
            self.facing = (self.facing + 1) % 4
        else:  # move
            self.row, self.column = self.cell_ahead()
            if (self.row, self.column) in self.remaining_food:
                self.remaining_food.remove((self.row, self.column))
                self.food_eaten += 1

    def run_instructions(self, instructions) -> None:
        for instruction in instructions:
            if self.is_finished():
                return
            if isinstance(instruction, tuple):
                _, branch_if_food, branch_otherwise = instruction
                food_is_ahead = self.cell_ahead() in self.remaining_food
                self.run_instructions(branch_if_food if food_is_ahead else branch_otherwise)
            else:
                self.perform(instruction)


class SantaFeAnt(Problem):
    name = "santa_fe_ant"
    grammar_path = GRAMMAR_DIRECTORY / "santa_fe_ant.bnf"
    success_threshold = 0.0
    fitness_description = "food pellets left uneaten out of 89 (lower is better)"

    def __init__(self, step_limit: int = 400, trail_path: Path = DATA_DIRECTORY / "santa_fe_trail.txt"):
        self.step_limit = step_limit
        self.food_cells, self.grid_rows, self.grid_columns = load_trail(trail_path)

    def training_fitness(self, phenotype: str) -> float:
        instructions = parse_ant_program(phenotype)
        simulation = AntSimulation(self.food_cells, self.grid_rows, self.grid_columns, self.step_limit)
        # Every grammar-generated program contains at least one action on every path,
        # so each pass through the program uses at least one step and the loop ends.
        while not simulation.is_finished():
            steps_left_before_this_pass = simulation.steps_left
            simulation.run_instructions(instructions)
            if simulation.steps_left == steps_left_before_this_pass:
                break  # defensive: a program with no actions would otherwise loop forever
        return float(len(self.food_cells) - simulation.food_eaten)
