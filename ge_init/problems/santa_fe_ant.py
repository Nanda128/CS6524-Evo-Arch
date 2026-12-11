"""The Santa Fe ant trail: a control problem; fitness is food left uneaten after 600 steps."""

import re

from ge_init.problems.base_problem import PROBLEM_DIRECTORY, Problem

EAST, SOUTH, WEST, NORTH = 0, 1, 2, 3
STEP_FOR_DIRECTION = {EAST: (0, 1), SOUTH: (1, 0), WEST: (0, -1), NORTH: (-1, 0)}
TOKEN_PATTERN = re.compile(r"if_food_ahead\(|move\(\)|left\(\)|right\(\)|,|\)")


def load_trail(trail_path):
    rows = [line for line in trail_path.read_text().splitlines() if line.strip()]
    food_cells = set()
    for row_index, row in enumerate(rows):
        for column_index, cell in enumerate(row):
            if cell == "#":
                food_cells.add((row_index, column_index))
    return frozenset(food_cells), len(rows), len(rows[0])


class AntProgramParser:
    def __init__(self, phenotype):
        self.tokens = TOKEN_PATTERN.findall(phenotype)
        self.position = 0

    def parse(self):
        return self.parse_sequence(stop_token=None)

    def parse_sequence(self, stop_token):
        instructions = []
        while self.position < len(self.tokens) and self.tokens[self.position] != stop_token:
            token = self.tokens[self.position]
            self.position += 1
            if token == "if_food_ahead(":
                instructions.append(self.parse_if_food_ahead())
            else:
                instructions.append(token.removesuffix("()"))
        return instructions

    def parse_if_food_ahead(self):
        branch_if_food = self.parse_sequence(stop_token=",")
        self.position += 1
        branch_otherwise = self.parse_sequence(stop_token=")")
        self.position += 1
        return "if", branch_if_food, branch_otherwise


def parse_ant_program(phenotype):
    return AntProgramParser(phenotype).parse()


class AntSimulation:
    def __init__(self, food_cells, grid_rows, grid_columns, step_limit):
        self.remaining_food = set(food_cells)
        self.grid_rows = grid_rows
        self.grid_columns = grid_columns
        self.steps_left = step_limit
        self.row = 0
        self.column = 0
        self.facing = EAST
        self.food_eaten = 0

    def cell_ahead(self):
        row_step, column_step = STEP_FOR_DIRECTION[self.facing]
        return (self.row + row_step) % self.grid_rows, (self.column + column_step) % self.grid_columns

    def is_finished(self):
        return self.steps_left <= 0 or not self.remaining_food

    def perform(self, action):
        if self.is_finished():
            return
        self.steps_left -= 1
        if action == "left":
            self.facing = (self.facing - 1) % 4
        elif action == "right":
            self.facing = (self.facing + 1) % 4
        elif action == "move":
            self.row, self.column = self.cell_ahead()
            if (self.row, self.column) in self.remaining_food:
                self.remaining_food.remove((self.row, self.column))
                self.food_eaten += 1

    def run(self, instructions):
        for instruction in instructions:
            if self.is_finished():
                return
            if isinstance(instruction, tuple):
                _, branch_if_food, branch_otherwise = instruction
                if self.cell_ahead() in self.remaining_food:
                    self.run(branch_if_food)
                else:
                    self.run(branch_otherwise)
            else:
                self.perform(instruction)


class SantaFeAnt(Problem):
    name = "santa_fe_ant"
    grammar_path = PROBLEM_DIRECTORY / "santa_fe_ant.bnf"
    success_threshold = 0.0
    fitness_description = "food pellets left uneaten out of 89 (lower is better)"

    def __init__(self, step_limit=600, trail_path=PROBLEM_DIRECTORY / "santa_fe_trail.txt"):
        self.step_limit = step_limit
        self.food_cells, self.grid_rows, self.grid_columns = load_trail(trail_path)

    def training_fitness(self, phenotype):
        instructions = parse_ant_program(phenotype)
        ant = AntSimulation(self.food_cells, self.grid_rows, self.grid_columns, self.step_limit)
        while not ant.is_finished():
            steps_left_before = ant.steps_left
            ant.run(instructions)
            if ant.steps_left == steps_left_before:
                break
        return float(len(self.food_cells) - ant.food_eaten)
