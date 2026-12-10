"""
Task 48: Numerical verification of LLM-generated reports.

Verify numerical claims against permitted MILP output
and authoritative scenario inputs.
"""

from __future__ import annotations

from copy import deepcopy

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

AI_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(AI_DIR))

from local_llm.serve_local_llm import (
    build_facts,
    schema_errors,
    SCHEMA_PATH,
)


def is_number(value: Any) -> bool:
    """Accept finite numbers, excluding Boolean values."""
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
    )


def resolve_fact_path(facts: dict, path: str) -> Any:
    """Resolve a nested field or an ID-based list reference."""

    current = facts

    for part in path.split("."):
        match = re.fullmatch(
            r"([A-Za-z_]\w*)(?:\[([A-Za-z_]\w*)=([^\[\]]+)\])?",
            part,
        )

        if not match:
            raise ValueError(f"Invalid fact path: {path}")

        field, selector, identifier = match.groups()

        if not isinstance(current, dict) or field not in current:
            raise ValueError(f"Unknown fact path: {path}")

        current = current[field]

        if selector is not None:
            if not isinstance(current, list):
                raise ValueError(f"Invalid list reference: {path}")

            matches = [
                item
                for item in current
                if isinstance(item, dict)
                and selector in item
                and str(item[selector]) == identifier
            ]

            if len(matches) != 1:
                raise ValueError(
                    f"Missing or ambiguous identifier: {path}"
                )

            current = matches[0]

    return current


def verify_value(actual: Any, expected: Any) -> bool:
    """Compare finite numerical values without extra rounding."""
    return (
        is_number(actual)
        and is_number(expected)
        and actual == expected
    )


def verify_key_figure(figure: dict, facts: dict) -> dict:
    """Verify a structured numerical claim."""

    path = figure.get("fact_path")
    actual = figure.get("value")

    result = {
        "fact_path": path,
        "actual": actual,
        "expected": None,
        "valid": False,
        "reason": None,
    }

    if not isinstance(path, str) or not path:
        result["reason"] = "INVALID_FACT_PATH"
        return result

    try:
        expected = resolve_fact_path(facts, path)
    except ValueError:
        result["reason"] = "UNKNOWN_FACT_PATH"
        return result

    if not is_number(expected):
        result["reason"] = "NON_NUMERIC_FACT"
        return result

    result["expected"] = expected

    if not is_number(actual):
        result["reason"] = "INVALID_NUMERIC_VALUE"
        return result

    if not verify_value(actual, expected):
        result["reason"] = "VALUE_MISMATCH"
        return result

    if not verify_unit(path, figure.get("unit"), facts):
        result["reason"] = "UNIT_MISMATCH"
        return result

    if not verify_label(path, figure.get("label")):
        result["reason"] = "LABEL_MISMATCH"
        return result

    result["valid"] = True
    result["reason"] = "MATCH"

    return result


def expected_unit(path: str) -> str | None:
    """Determine the expected unit for a supported fact."""

    field = path.rsplit(".", 1)[-1]

    if field.endswith("_ml_per_day") or field in {
        "minimum_withdrawal_ml_per_day_override",
        "max_available_ml_per_day_override",
    }:
        return "ML/day"

    if field.endswith("_percent"):
        return "%"

    if field.endswith("_cost") or field == "objective_value":
        return "cost units"

    if field.endswith("_count"):
        return "count"

    return None


def verify_unit(path: str, unit: str, facts: dict) -> bool:
    """Verify the unit associated with a numerical fact."""

    expected = expected_unit(path)

    if re.fullmatch(r"scenario_inputs\.quality_limits\.parameters\.\w+\.(min|max)", path):
        try:
            expected = resolve_fact_path(facts, path.rsplit(".", 1)[0] + ".unit")
        except ValueError:
            return False

    if path.endswith(".reported_value"):
        parent_path = path.rsplit(".", 1)[0]

        try:
            expected = resolve_fact_path(
                facts, parent_path + ".reported_unit"
            )
        except ValueError:
            return False

    if not isinstance(expected, str):
        return False

    if not isinstance(unit, str):
        return False

    return unit.strip() == expected.strip()

SUMMARY_LABELS = {
    'summary.total_demand_ml_per_day': ('Total demand',),
    'summary.total_withdrawal_ml_per_day': ('Total withdrawal',),
    'summary.total_treated_ml_per_day': ('Total treated', 'Total treated water'),
    'summary.total_delivered_ml_per_day': ('Total delivered', 'Total delivered water'),
    'summary.selected_source_count': ('Selected source count', 'Selected sources'),
    'summary.active_plant_count': ('Active plant count', 'Active plants'),
    'summary.costs.total_cost': ('Total cost',),
    'summary.costs.total_source_fixed_cost': ('Total source fixed cost',),
    'summary.costs.total_source_variable_cost': ('Total source variable cost',),
    'summary.costs.total_plant_fixed_cost': ('Total plant fixed cost',),
    'summary.costs.total_plant_variable_cost': ('Total plant variable cost',),
    'solver.objective_value': ('Objective value', 'Solver objective value'),
}

ENTITY_LABELS = {
    'sources': ('source_id', 'Source', {
        'withdrawal_ml_per_day': 'withdrawal',
        'utilisation_percent': 'utilisation',
        'blend_ratio_percent': 'blend ratio',
        'variable_withdrawal_cost': 'variable withdrawal cost',
        'total_source_cost': 'total source cost',
    }),
    'plants': ('plant_id', 'Plant', {
        'throughput_ml_per_day': 'throughput',
        'utilisation_percent': 'utilisation',
        'variable_treatment_cost': 'variable treatment cost',
        'total_plant_cost': 'total plant cost',
    }),
    'demand_zones': ('zone_id', 'Zone', {
        'delivered_ml_per_day': 'delivered water',
        'surplus_ml_per_day': 'surplus',
        'unmet_demand_ml_per_day': 'unmet demand',
    }),
}


def verify_label(path: str, label: Any) -> bool:
    """Accept only recognised labels for the exact field and entity."""
    if not isinstance(label, str):
        return False

    allowed = SUMMARY_LABELS.get(path, ())
    match = re.fullmatch(
        r'(\w+)\[(\w+)=([^\[\]]+)\]\.(\w+)', path
    )
    if match:
        collection, selector, identifier, field = match.groups()
        spec = ENTITY_LABELS.get(collection)
        if spec and selector == spec[0] and field in spec[2]:
            prefix, metric = spec[1], spec[2][field]
            allowed = (f'{prefix} {identifier} {metric}',)

    if path.startswith("scenario_inputs."):
        allowed = scenario_labels(path)

    # Keep identifiers case-sensitive; normalise only whitespace.
    return ' '.join(label.split()) in allowed


SCENARIO_ENTITIES = {
    "sources": ("source_id", "Source", {
        "minimum_withdrawal_ml_per_day_override": "minimum withdrawal override",
        "max_available_ml_per_day_override": "maximum withdrawal override",
        "fixed_activation_cost": "fixed activation cost",
    }),
    "network.plants": ("plant_id", "Plant", {
        "minimum_processing_capacity_ml_per_day": "minimum processing capacity",
        "maximum_processing_capacity_ml_per_day": "maximum processing capacity",
        "fixed_activation_cost": "fixed activation cost",
    }),
    "network.demand_zones": ("zone_id", "Zone", {
        "demand_ml_per_day": "required demand",
    }),
    "network.source_to_plant_links": ("link_id", "Source-to-plant link", {
        "maximum_flow_ml_per_day": "maximum flow",
    }),
    "network.plant_to_zone_links": ("link_id", "Plant-to-zone link", {
        "maximum_flow_ml_per_day": "maximum flow",
    }),
}


def scenario_labels(path: str) -> tuple:
    """Recognise explicit scenario parameters, not optimisation results."""
    match = re.fullmatch(
        r"scenario_inputs\.(sources|network\.\w+)\[(\w+)=([^\[\]]+)\]\.(\w+)", path
    )
    if match:
        collection, selector, identifier, field = match.groups()
        spec = SCENARIO_ENTITIES.get(collection)
        if spec and selector == spec[0] and field in spec[2]:
            return (f"{spec[1]} {identifier} {spec[2][field]}",)
    match = re.fullmatch(
        r"scenario_inputs\.quality_limits\.parameters\.(ph|alkalinity|turbidity)\.(min|max)", path
    )
    if match:
        parameter, bound = match.groups()
        name = {"ph": "pH", "alkalinity": "Alkalinity", "turbidity": "Turbidity"}[parameter]
        return (f"{name} {'minimum' if bound == 'min' else 'maximum'} limit",)
    return ()


def add_scenario_facts(facts: dict, scenario: dict) -> dict:
    """Add allowlisted scenario inputs without changing the original facts.

    Matching IDs are necessary but do not prove identical scenario contents.
    The caller must supply the actual scenario used for the MILP run.
    """
    scenario_id = scenario.get("scenario_id")
    if not isinstance(scenario_id, str) or not scenario_id or scenario_id != facts.get("scenario", {}).get("scenario_id"):
        raise ValueError("SCENARIO_ID_MISMATCH")
    combined = deepcopy(facts)
    inputs = {"sources": [], "network": {}, "quality_limits": {"parameters": {}}}
    for collection, (selector, _, fields) in SCENARIO_ENTITIES.items():
        if collection == "sources":
            rows = scenario.get("sources", [])
            target, key = inputs, "sources"
        else:
            key = collection.split(".")[1]
            rows = scenario.get("network", {}).get(key, [])
            target = inputs["network"]
        target[key] = []
        for row in rows:
            if selector == "link_id":
                endpoints = ("source_id", "plant_id") if key == "source_to_plant_links" else ("plant_id", "zone_id")
                if any(not isinstance(row.get(k), str) or not row[k] for k in endpoints):
                    continue
                identifier = "->".join(row[k] for k in endpoints)
            else:
                identifier = row.get(selector)
            if not isinstance(identifier, str) or not identifier:
                continue
            target[key].append({selector: identifier, **{field: row[field] for field in fields if is_number(row.get(field))}})
    for parameter, row in scenario.get("quality_limits", {}).get("parameters", {}).items():
        if parameter not in {"ph", "alkalinity", "turbidity"}:
            continue
        inputs["quality_limits"]["parameters"][parameter] = {
            "unit": row.get("unit"), **{bound: row[bound] for bound in ("min", "max") if is_number(row.get(bound))}
        }
    combined["scenario_inputs"] = inputs
    return combined


# Conservative controlled-language check: do not infer meaning from a
# number appearing elsewhere in the facts. Unsupported wording is rejected.
NUMBER_WORDS = re.compile(
    r'\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|'
    r'twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|'
    r'twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundreds?|'
    r'thousands?|millions?|billions?|trillions?|half|halves|quarters?|'
    r'double|twice|first|second|third|single|dozens?|both)\b', re.IGNORECASE
)

# Quantity claims made without a number also require verification.
QUANTIFIER_WORDS = re.compile(
    r'\b(?:all|every|none|fully|entire|entirely|completely|'
    r'full capacity|at capacity|maximum|minimum)\b', re.IGNORECASE
)


def verify_narrative(text: str, figures: list, facts: dict) -> dict:
    """Check numeric sentences using verified, canonical key figures.

    Unsupported numeric wording requires fallback/manual review. This is
    not a general natural-language entailment or semantic checker.
    """
    if not isinstance(text, str):
        return {"valid": False, "issues": ["INVALID_TEXT"]}
    allowed = set()
    for figure in figures:
        if not verify_key_figure(figure, facts)["valid"]:
            continue
        value = figure["value"]
        # Preserve exact values; allow ordinary thousands separators.
        forms = {str(value), format(value, ',')}
        if isinstance(value, float) and value.is_integer():
            forms.update({str(int(value)), format(int(value), ',')})
        for form in forms:
            allowed.add(f'{figure["label"]} is {form} {figure["unit"]}'.strip())
            if figure["unit"] == "%":
                allowed.add(f'{figure["label"]} is {form}%')
    issues = []
    # Split only on sentence punctuation followed by whitespace or end,
    # preserving decimal points. Newlines are separate claims.
    for sentence in re.split(r'[.!?](?=\s|$)|[\r\n]+', text):
        sentence = ' '.join(sentence.split())
        if not sentence:
            continue
        if (any(c.isnumeric() for c in sentence)
                or NUMBER_WORDS.search(sentence)
                or QUANTIFIER_WORDS.search(sentence)):
            if sentence not in allowed:
                issues.append(f'UNVERIFIED_NUMERIC_TEXT: {sentence}')
    return {"valid": not issues, "issues": issues}


def verify_report(report: dict, output: dict, scenario: dict) -> dict:
    """Verify a report against fresh, gated MILP facts and scenario inputs."""
    errors = schema_errors(report, json.loads(SCHEMA_PATH.read_text(encoding='utf-8')))
    result = {'valid': False, 'mode': None, 'issues': errors, 'figures': []}
    if errors:
        return result
    try:
        facts = build_facts(output)
        result['mode'] = facts.get('mode')
        if result['mode'] not in {'VALID', 'NO_SOLUTION', 'INVALID_OUTPUT'}:
            raise ValueError('UNKNOWN_GATE_MODE')
        facts = add_scenario_facts(facts, scenario)
    except (ValueError, TypeError, KeyError, AttributeError) as exc:
        errors.append(f'INVALID_INPUT: {exc}')
        return result
    figures = report['key_figures']
    if len(figures) > 6:
        errors.append('TOO_MANY_KEY_FIGURES')
    for i, figure in enumerate(figures):
        check = verify_key_figure(figure, facts)
        result['figures'].append(check)
        if not check['valid']:
            errors.append(f"key_figures[{i}]: {check['reason']}")
    for field, value in [('headline', report['headline']), ('summary', report['summary'])] + [(f'caveats[{i}]', v) for i, v in enumerate(report['caveats'])]:
        check = verify_narrative(value, figures, facts)
        errors.extend(f'{field}: {issue}' for issue in check['issues'])
    result['valid'] = not errors
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('report', 'output', 'scenario'):
        parser.add_argument('--' + name, required=True, type=Path)
    args = parser.parse_args()
    try:
        result = verify_report(*(json.loads(getattr(args, name).read_text(encoding='utf-8')) for name in ('report', 'output', 'scenario')))
    except (OSError, ValueError, TypeError) as exc:
        result = {'valid': False, 'issues': [str(exc)]}
    print(json.dumps(result, indent=2))
    return 0 if result['valid'] else 1


if __name__ == '__main__':
    sys.exit(main())
