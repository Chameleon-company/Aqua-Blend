"""Task 48 regression tests; no live Ollama server required."""
import json
from copy import deepcopy
from pathlib import Path

import pytest

from verify_text import (add_scenario_facts, build_facts, resolve_fact_path,
                         verify_key_figure, verify_report, verify_value)

AI = Path(__file__).resolve().parent.parent


@pytest.fixture
def output():
    return json.loads((AI / 'milp_output_agreement/fixtures/feasible.json').read_text(encoding='utf-8'))


@pytest.fixture
def scenario():
    return json.loads((AI.parent / 'MILP/config/scenarios/base_scenarios_v1.json').read_text(encoding='utf-8'))


@pytest.fixture
def report():
    return {'headline': 'Optimisation completed.',
            'summary': 'Total cost is 533,000 cost units.', 'caveats': [],
            'key_figures': [{'label': 'Total cost', 'value': 533000,
                             'unit': 'cost units', 'fact_path': 'summary.costs.total_cost'}]}


@pytest.mark.parametrize('value,expected,valid', [(700,700,True),(300,700,False),(True,1,False),(float('nan'),1,False)])
def test_numeric(value, expected, valid):
    assert verify_value(value, expected) is valid


@pytest.mark.parametrize('change,reason', [({'value':534000},'VALUE_MISMATCH'),({'unit':'USD'},'UNIT_MISMATCH'),({'label':'Treatment cost'},'LABEL_MISMATCH'),({'fact_path':'summary.missing'},'UNKNOWN_FACT_PATH')])
def test_bad_figure(output, report, change, reason):
    figure = report['key_figures'][0]
    figure.update(change)
    assert verify_key_figure(figure, build_facts(output))['reason'] == reason


def test_source_context(output):
    facts = build_facts(output)
    figure = {'label':'Source 225103 withdrawal','value':700,'unit':'ML/day','fact_path':'sources[source_id=225103].withdrawal_ml_per_day'}
    assert verify_key_figure(figure, facts)['valid']
    for change in ({'value':300}, {'label':'Source 229421 withdrawal'}, {'unit':'mL/day'}):
        assert not verify_key_figure(dict(figure, **change), facts)['valid']


def test_ambiguous_path():
    with pytest.raises(ValueError):
        resolve_fact_path({'sources':[{'source_id':'a'},{'source_id':'a'}]}, 'sources[source_id=a].value')


def test_scenario_capacity(output, scenario):
    facts = add_scenario_facts(build_facts(output), scenario)
    figure = {'label':'Source 233217 maximum withdrawal override','value':680,'unit':'ML/day','fact_path':'scenario_inputs.sources[source_id=233217].max_available_ml_per_day_override'}
    assert verify_key_figure(figure, facts)['valid']
    assert not verify_key_figure(dict(figure,value=200), facts)['valid']


def test_scenario_mismatch(output, scenario, report):
    scenario['scenario_id'] = 'different'
    assert not verify_report(report, output, scenario)['valid']


def test_valid_report(output, scenario, report):
    assert verify_report(report, output, scenario)['valid']


@pytest.mark.parametrize('field,text', [
    ('summary', 'Total cost is 534,000 cost units.'),
    ('headline', 'Treatment cost is 533,000 cost units.'),
    ('caveats', 'There are nine sources.'),
    ('summary', 'Total cost is 533,000 USD.'),
    ('headline', 'Millions of litres were delivered.'),
    ('summary', 'Savings reached hundreds of thousands of dollars.'),
    ('headline', 'Every source was used at full capacity.'),
    ('summary', 'All demand was fully met.'),
])
def test_bad_narrative(output, scenario, report, field, text):
    report[field] = [text] if field == 'caveats' else text
    assert not verify_report(report, output, scenario)['valid']


def test_missing_schema_field(output, scenario, report):
    del report['headline']
    assert not verify_report(report, output, scenario)['valid']


def test_figure_limit(output, scenario, report):
    report['key_figures'] *= 7
    assert not verify_report(report, output, scenario)['valid']


def test_infeasible_cost(scenario, report):
    output = json.loads((AI / 'milp_output_agreement/fixtures/infeasible.json').read_text(encoding='utf-8'))
    report['key_figures'][0]['value'] = 0
    report['summary'] = 'Total cost is 0 cost units.'
    result = verify_report(report, output, scenario)
    assert result['mode'] == 'NO_SOLUTION'
    assert not result['valid']
