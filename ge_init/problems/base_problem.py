from pathlib import Path

REPOSITORY_ROOT = Path(__file__).resolve().parents[2]
GRAMMAR_DIRECTORY = REPOSITORY_ROOT / "grammars"
DATA_DIRECTORY = REPOSITORY_ROOT / "data"


class Problem:
    name = "problem"
    grammar_path = None
    success_threshold = 0.0
    fitness_description = ""

    def training_fitness(self, phenotype):
        raise NotImplementedError

    def test_fitness(self, phenotype):
        return None
