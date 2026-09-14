from __future__ import annotations

import random
from dataclasses import dataclass
from typing import NamedTuple


class Part(NamedTuple):
    width: float
    height: float
    allow_rotation: bool = True


@dataclass
class FreeRectangle:
    sheet_id: int
    x: float
    y: float
    width: float
    height: float

    @property
    def area(self) -> float:
        return self.width * self.height


@dataclass(frozen=True)
class Placement:
    part_index: int
    sheet_id: int
    x: float
    y: float
    width: float
    height: float
    rotated: bool


def decode_layout(
    order: list[int],
    rotations: list[int],
    parts: list[Part],
    sheet_width: float,
    sheet_height: float,
    kerf: float,
) -> tuple[int, list[Placement], float]:
    free_rectangles: list[FreeRectangle] = []
    placements: list[Placement] = []
    sheets_used = 0

    def add_sheet() -> None:
        nonlocal sheets_used
        free_rectangles.append(
            FreeRectangle(sheets_used, 0, 0, sheet_width, sheet_height)
        )
        sheets_used += 1

    add_sheet()
    for part_index, rotation_flag in zip(order, rotations, strict=True):
        part = parts[part_index]
        rotated = part.allow_rotation and rotation_flag == 1
        part_width, part_height = (
            (part.height, part.width) if rotated else (part.width, part.height)
        )
        if part_width > sheet_width or part_height > sheet_height:
            if part.allow_rotation and part_height <= sheet_width and part_width <= sheet_height:
                part_width, part_height = part_height, part_width
                rotated = not rotated
            else:
                raise ValueError(f"Part {part_index + 1} ({part.width} x {part.height} in) cannot fit usable stock {sheet_width} x {sheet_height} in in either permitted orientation")

        candidates = [
            (rectangle.area, index)
            for index, rectangle in enumerate(free_rectangles)
            if rectangle.width >= part_width and rectangle.height >= part_height
        ]
        if not candidates:
            add_sheet()
            target_index = len(free_rectangles) - 1
        else:
            _, target_index = min(candidates)

        target = free_rectangles.pop(target_index)
        placements.append(Placement(
            part_index=part_index,
            sheet_id=target.sheet_id,
            x=target.x,
            y=target.y,
            width=part_width,
            height=part_height,
            rotated=rotated,
        ))

        top_height = target.height - part_height - kerf
        if top_height > 0:
            free_rectangles.append(FreeRectangle(
                target.sheet_id,
                target.x,
                target.y + part_height + kerf,
                target.width,
                top_height,
            ))

        right_width = target.width - part_width - kerf
        if right_width > 0:
            free_rectangles.append(FreeRectangle(
                target.sheet_id,
                target.x + part_width + kerf,
                target.y,
                right_width,
                part_height,
            ))

    largest_offcut = max((rectangle.area for rectangle in free_rectangles), default=0.0)
    return sheets_used, placements, largest_offcut


def _order_crossover(parent_one: list[int], parent_two: list[int], rng: random.Random) -> list[int]:
    size = len(parent_one)
    if size < 2:
        return parent_one.copy()
    start, end = sorted(rng.sample(range(size), 2))
    child = [-1] * size
    child[start:end + 1] = parent_one[start:end + 1]
    remaining = [item for item in parent_two if item not in child[start:end + 1]]
    fill_index = (end + 1) % size
    for item in remaining:
        while child[fill_index] != -1:
            fill_index = (fill_index + 1) % size
        child[fill_index] = item
    return child


def run_optimizer(
    parts: list[Part],
    *,
    sheet_width: float,
    sheet_height: float,
    kerf: float,
    population_size: int = 40,
    generations: int = 60,
    seed: int = 42,
) -> tuple[int, list[Placement], float]:
    if not parts:
        raise ValueError("At least one part is required")
    rng = random.Random(seed)
    part_count = len(parts)
    population = [
        (
            rng.sample(range(part_count), part_count),
            [rng.choice((0, 1)) for _ in range(part_count)],
        )
        for _ in range(population_size)
    ]
    # Include predictable shop-floor layouts before exploring random candidates.
    # Random rotation genes alone can miss a uniform three-up arrangement.
    baseline_orders = [list(range(part_count)), sorted(range(part_count), key=lambda i: parts[i].width * parts[i].height, reverse=True)]
    baselines = [(order.copy(), [rotation] * part_count) for order in baseline_orders for rotation in (0, 1)]
    population[:min(len(baselines), population_size)] = baselines[:population_size]
    best_fitness = -1.0
    best_layout: tuple[int, list[Placement], float] | None = None

    for _ in range(generations):
        scores: list[float] = []
        for order, rotations in population:
            layout = decode_layout(
                order, rotations, parts, sheet_width, sheet_height, kerf
            )
            sheets_used, _, largest_offcut = layout
            # The fractional penalty is below one sheet: a larger offcut must
            # never make buying an extra sheet preferable, even on large jobs.
            offcut_ratio = largest_offcut / (sheet_width * sheet_height)
            fitness = 1.0 / (sheets_used + (1.0 - offcut_ratio) * 0.01)
            scores.append(fitness)
            if fitness > best_fitness:
                best_fitness = fitness
                best_layout = layout

        weights = [score + 0.001 for score in scores]
        new_population: list[tuple[list[int], list[int]]] = []
        for _ in range(population_size // 2):
            parent_one, parent_two = rng.choices(population, weights=weights, k=2)
            child_orders = (
                _order_crossover(parent_one[0], parent_two[0], rng),
                _order_crossover(parent_two[0], parent_one[0], rng),
            )
            child_rotations = (
                [one if rng.random() < 0.5 else two for one, two in zip(parent_one[1], parent_two[1], strict=True)],
                [two if rng.random() < 0.5 else one for one, two in zip(parent_one[1], parent_two[1], strict=True)],
            )
            for child_order, rotations in zip(child_orders, child_rotations, strict=True):
                if part_count > 1 and rng.random() < 0.15:
                    first, second = rng.sample(range(part_count), 2)
                    child_order[first], child_order[second] = child_order[second], child_order[first]
                for index in range(part_count):
                    if rng.random() < 0.05:
                        rotations[index] = 1 - rotations[index]
                new_population.append((child_order, rotations))
        elite_indices = sorted(range(len(population)), key=lambda i: scores[i], reverse=True)[:2]
        elites = [(population[i][0].copy(), population[i][1].copy()) for i in elite_indices]
        population = (elites + new_population)[:population_size]

    assert best_layout is not None
    return best_layout
