import math


class FitnessEvaluator:
    def __init__(self, problem):
        self.problem = problem
        self.fitness_cache = {}
        self.evaluations_used = 0
        self.cache_hits = 0
        self.best_fitness_so_far = math.inf
        self.best_individual_so_far = None
        self.best_so_far_trace = []
        self.evaluations_to_target = None

    def evaluate(self, individual):
        self.evaluations_used += 1
        individual.fitness = self.fitness_of(individual)
        if individual.fitness < self.best_fitness_so_far:
            self.record_new_best(individual)
        return individual.fitness

    def fitness_of(self, individual):
        if not individual.is_valid:
            return math.inf
        if individual.phenotype in self.fitness_cache:
            self.cache_hits += 1
            return self.fitness_cache[individual.phenotype]
        fitness = self.problem.training_fitness(individual.phenotype)
        self.fitness_cache[individual.phenotype] = fitness
        return fitness

    def record_new_best(self, individual):
        self.best_fitness_so_far = individual.fitness
        self.best_individual_so_far = individual
        self.best_so_far_trace.append((self.evaluations_used, individual.fitness))
        reached_target = individual.fitness <= self.problem.success_threshold
        if reached_target and self.evaluations_to_target is None:
            self.evaluations_to_target = self.evaluations_used
