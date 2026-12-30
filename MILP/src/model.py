"""Build and solve the AquaBlend network MILP using Pyomo and HiGHS.

The model consumes validated ModelParameters from preprocessing.
Sets, variables, constraints and the objective are constructed separately.

The shared decision variables are:

``alpha[s]``
    Binary source-activation decision.

``a[s]``
    Total water withdrawn from source ``s`` in ML/day.

``beta[t]``
    Binary treatment-plant activation decision.

``gamma[s, t]`` and ``b[s, t]``
    Binary link activation and continuous flow from source ``s`` to plant ``t``.

``delta[t, z]`` and ``c[t, z]``
    Binary link activation and continuous flow from plant ``t`` to zone ``z``.

``sigma[t, r]``
    Binary activation of removal process r at plant t.

``e[t, r, p]``
    Load of parameter p removed by process r at plant t.

``l[t, p, i]``
    Remaining quality load after stage i (stage 0 is untreated inlet load).

The objective minimises existing network operating costs plus fixed and
load-based removal costs.
"""

from __future__ import annotations

import pyomo.environ as pyo
from pyomo.opt import TerminationCondition, SolverStatus
from src.preprocessing import ModelParameters

SOLVER = "appsi_highs"


def define_sets(m: pyo.ConcreteModel, p: ModelParameters) -> None:
    """Define the source, plant, zone, quality, and network-arc index sets."""
    m.S = pyo.Set(initialize=p.source_ids)
    m.T = pyo.Set(initialize=p.plant_ids)
    m.Z = pyo.Set(initialize=p.zone_ids)
    m.P = pyo.Set(initialize=p.quality_parameter_ids)
    m.ST = pyo.Set(initialize=p.source_plant_arcs, dimen=2)
    m.TZ = pyo.Set(initialize=p.plant_zone_arcs, dimen=2)

    # Plant-process pairs (t, r), containing only the removal processes installed at each plant.
    m.TR = pyo.Set(
        dimen=2,
        initialize={
            (t, r) for t in p.plant_ids for r in p.removal_processes_by_plant[t]
        },
    )
    # Plant-process-quality triples (t, r, p) for which a treatment stage is defined.
    # Preprocessing determines each process's stage number through removal_stage_index[(t, r, p)].
    m.TRP = pyo.Set(dimen=3, initialize=p.removal_stage_index.keys())

    # Plant-quality-stage triples (t, p, i) used to track contaminant loads.
    # Stage 0 represents the untreated inlet; stages 1 through removal_stage_count
    # represent the loads after each successive removal process.
    m.TPI = pyo.Set(
        dimen=3,
        initialize=[
            (t, quality, i)
            for t in p.plant_ids
            for quality in p.quality_parameter_ids
            for i in range(p.removal_stage_count[t, quality] + 1)
        ],
    )


def define_variables(m: pyo.ConcreteModel) -> None:
    """Define the shared activation, withdrawal, and network-flow variables.

    Parameters
    ----------
    m:
        Pyomo model containing the index sets created by :func:`define_sets`.
    """
    m.alpha = pyo.Var(m.S, domain=pyo.Binary)
    m.a = pyo.Var(m.S, domain=pyo.NonNegativeReals)
    m.beta = pyo.Var(m.T, domain=pyo.Binary)
    m.gamma = pyo.Var(m.ST, domain=pyo.Binary)
    m.b = pyo.Var(m.ST, domain=pyo.NonNegativeReals)
    m.delta = pyo.Var(m.TZ, domain=pyo.Binary)
    m.c = pyo.Var(m.TZ, domain=pyo.NonNegativeReals)

    # Whether removal process r is active at plant t
    m.sigma = pyo.Var(m.TR, domain=pyo.Binary)
    # Contaminant load removed by process r for parameter p
    m.e = pyo.Var(m.TRP, domain=pyo.NonNegativeReals)
    # Contaminant load remaining after stage i
    m.l = pyo.Var(m.TPI, domain=pyo.NonNegativeReals)

def fix_unused_removal_activations(
    m: pyo.ConcreteModel,
    p: ModelParameters,
) -> None:
    """Fix processes that cannot remove any load to inactive."""

    capable = {
        (t, r)
        for t, r, quality in m.TRP
        if (
            p.removal_max_fraction[t, r, quality]
            * p.inlet_quality_ub[t, quality]
            * p.plant_max_throughput[t]
        ) > 0
    }

    for t, r in m.TR:
        if (t, r) not in capable:
            m.sigma[t, r].fix(0)

def set_constraints(m: pyo.ConcreteModel, p: ModelParameters) -> None:
    """Add demand, capacity, flow-balance, link and quality constraints."""

    # Group connected arcs once so individual rules only describe model equations
    incoming_to_plant = {plant_id: [] for plant_id in p.plant_ids}
    outgoing_from_source = {source_id: [] for source_id in p.source_ids}
    outgoing_from_plant = {plant_id: [] for plant_id in p.plant_ids}
    incoming_to_zone = {zone_id: [] for zone_id in p.zone_ids}

    for source_id, plant_id in p.source_plant_arcs:
        arc = (source_id, plant_id)
        outgoing_from_source[source_id].append(arc)
        incoming_to_plant[plant_id].append(arc)

    for plant_id, zone_id in p.plant_zone_arcs:
        arc = (plant_id, zone_id)
        outgoing_from_plant[plant_id].append(arc)
        incoming_to_zone[zone_id].append(arc)

    # Satisfy each zone's demand - positive demand without incoming arcs is infeasible
    def demand_satisfaction_rule(
        model: pyo.ConcreteModel,
        zone_id: str,
    ):
        incoming_arcs = incoming_to_zone[zone_id]

        if not incoming_arcs:
            if p.demand_by_zone[zone_id] == 0:
                return pyo.Constraint.Skip
            return pyo.Constraint.Infeasible

        incoming_flow = pyo.quicksum(model.c[arc] for arc in incoming_arcs)

        return incoming_flow >= p.demand_by_zone[zone_id]

    m.demand_satisfaction = pyo.Constraint(
        m.Z,
        rule=demand_satisfaction_rule,
    )

    # A source's withdrawal limits apply when that source is active
    def source_min_withdrawal_rule(
        model: pyo.ConcreteModel,
        source_id: str,
    ):
        return (
            model.a[source_id]
            >= p.source_min_withdrawal[source_id] * model.alpha[source_id]
        )

    m.source_min_withdrawal = pyo.Constraint(
        m.S,
        rule=source_min_withdrawal_rule,
    )

    def source_max_withdrawal_rule(
        model: pyo.ConcreteModel,
        source_id: str,
    ):
        return (
            model.a[source_id]
            <= p.source_max_withdrawal[source_id] * model.alpha[source_id]
        )

    m.source_max_withdrawal = pyo.Constraint(
        m.S,
        rule=source_max_withdrawal_rule,
    )

    # All water withdrawn from a source must enter its outgoing links
    def source_flow_balance_rule(
        model: pyo.ConcreteModel,
        source_id: str,
    ):
        outgoing_arcs = outgoing_from_source[source_id]
        outgoing_flow = pyo.quicksum(model.b[arc] for arc in outgoing_arcs)

        return model.a[source_id] == outgoing_flow

    m.source_flow_balance = pyo.Constraint(
        m.S,
        rule=source_flow_balance_rule,
    )

    # Total volume of water entering each plant
    def plant_inflow_rule(
        model,
        plant_id,
    ):
        return pyo.quicksum(model.b[arc] for arc in incoming_to_plant[plant_id])

    m.plant_inflow = pyo.Expression(
        m.T,
        rule=plant_inflow_rule,
    )

    # Quality load entering each plant for each parameter
    def inlet_quality_load_rule(
        model,
        plant_id,
        quality,
    ):
        return pyo.quicksum(
            p.source_quality[source_id, quality] * model.b[source_id, plant_id]
            for source_id, _ in incoming_to_plant[plant_id]
        )

    m.inlet_quality_load = pyo.Expression(
        m.T,
        m.P,
        rule=inlet_quality_load_rule,
    )

    # A plant's throughput limits apply when that plant is active
    def plant_min_throughput_rule(
        model: pyo.ConcreteModel,
        plant_id: str,
    ):
        return (
            model.plant_inflow[plant_id]
            >= p.plant_min_throughput[plant_id] * model.beta[plant_id]
        )

    m.plant_min_throughput = pyo.Constraint(
        m.T,
        rule=plant_min_throughput_rule,
    )

    def plant_max_throughput_rule(
        model: pyo.ConcreteModel,
        plant_id: str,
    ):
        return (
            model.plant_inflow[plant_id]
            <= p.plant_max_throughput[plant_id] * model.beta[plant_id]
        )

    m.plant_max_throughput = pyo.Constraint(
        m.T,
        rule=plant_max_throughput_rule,
    )

    # Total inflow equals total outflow at each connected plant
    def plant_flow_balance_rule(
        model: pyo.ConcreteModel,
        plant_id: str,
    ):
        incoming_arcs = incoming_to_plant[plant_id]
        outgoing_arcs = outgoing_from_plant[plant_id]

        if not incoming_arcs and not outgoing_arcs:
            return pyo.Constraint.Skip

        outflow = pyo.quicksum(model.c[arc] for arc in outgoing_arcs)

        return model.plant_inflow[plant_id] == outflow

    m.plant_flow_balance = pyo.Constraint(
        m.T,
        rule=plant_flow_balance_rule,
    )

    # Link flow cannot exceed capacity and requires link activation
    def source_plant_link_capacity_rule(
        model: pyo.ConcreteModel,
        source_id: str,
        plant_id: str,
    ):
        return (
            model.b[source_id, plant_id]
            <= p.source_plant_link_capacity[source_id, plant_id]
            * model.gamma[source_id, plant_id]
        )

    m.source_plant_link_capacity = pyo.Constraint(
        m.ST,
        rule=source_plant_link_capacity_rule,
    )

    def plant_zone_link_capacity_rule(
        model: pyo.ConcreteModel,
        plant_id: str,
        zone_id: str,
    ):
        return (
            model.c[plant_id, zone_id]
            <= p.plant_zone_link_capacity[plant_id, zone_id]
            * model.delta[plant_id, zone_id]
        )

    m.plant_zone_link_capacity = pyo.Constraint(
        m.TZ,
        rule=plant_zone_link_capacity_rule,
    )

    # An active link requires its upstream source or plant to be active
    def source_link_activation_rule(
        model: pyo.ConcreteModel,
        source_id: str,
        plant_id: str,
    ):
        return model.gamma[source_id, plant_id] <= model.alpha[source_id]

    m.source_link_activation = pyo.Constraint(
        m.ST,
        rule=source_link_activation_rule,
    )

    def plant_link_activation_rule(
        model: pyo.ConcreteModel,
        plant_id: str,
        zone_id: str,
    ):
        return model.delta[plant_id, zone_id] <= model.beta[plant_id]

    m.plant_link_activation = pyo.Constraint(
        m.TZ,
        rule=plant_link_activation_rule,
    )

    # The incoming blend must be within plant-specific inlet limits (eq. 10)
    # Plants with no incoming arcs have no inlet blend to check
    def inlet_quality_lower_rule(
        model,
        plant_id,
        quality,
    ):
        if not incoming_to_plant[plant_id]:
            return pyo.Constraint.Skip
        return (
            model.inlet_quality_load[plant_id, quality]
            >= p.inlet_quality_lb[plant_id, quality] * model.plant_inflow[plant_id]
        )

    def inlet_quality_upper_rule(
        model,
        plant_id,
        quality,
    ):
        if not incoming_to_plant[plant_id]:
            return pyo.Constraint.Skip
        return (
            model.inlet_quality_load[plant_id, quality]
            <= p.inlet_quality_ub[plant_id, quality] * model.plant_inflow[plant_id]
        )

    m.inlet_quality_lb = pyo.Constraint(m.T, m.P, rule=inlet_quality_lower_rule)
    m.inlet_quality_ub = pyo.Constraint(m.T, m.P, rule=inlet_quality_upper_rule)

    # Stage 0: the untreated inlet quality load (before removal) (eq. 12)
    def initial_quality_load_rule(
        model,
        plant_id,
        quality,
    ):
        return (
            model.l[plant_id, quality, 0] == model.inlet_quality_load[plant_id, quality]
        )

    m.initial_quality_load = pyo.Constraint(m.T, m.P, rule=initial_quality_load_rule)

    # Each removal stage reduces the load remaining from the prior stage (eq. 13)
    def removal_load_balance_rule(
        model,
        plant_id,
        process_id,
        quality,
    ):
        stage = p.removal_stage_index[plant_id, process_id, quality]
        return (
            model.l[plant_id, quality, stage]
            == model.l[plant_id, quality, stage - 1]
            - model.e[plant_id, process_id, quality]
        )

    m.removal_load_balance = pyo.Constraint(m.TRP, rule=removal_load_balance_rule)

    # The removal capability of each process is limited by the remaining load and
    # the process's maximum removal fraction (eq. 14)
    def removal_capability_rule(
        model,
        plant_id,
        process_id,
        quality,
    ):
        i = p.removal_stage_index[plant_id, process_id, quality]
        return (
            model.e[plant_id, process_id, quality]
            <= p.removal_max_fraction[plant_id, process_id, quality]
            * model.l[plant_id, quality, i - 1]
        )

    m.removal_capability = pyo.Constraint(m.TRP, rule=removal_capability_rule)

    # Inactive processes remove nothing; active removal has a big-M bound (eq. 15)
    def removal_activation_rule(
        model,
        plant_id,
        process_id,
        quality,
    ):
        return (
            model.e[plant_id, process_id, quality]
            <= p.removal_max_fraction[plant_id, process_id, quality]
            * p.inlet_quality_ub[plant_id, quality]
            * p.plant_max_throughput[plant_id]
            * model.sigma[plant_id, process_id]
        )

    m.removal_activation = pyo.Constraint(m.TRP, rule=removal_activation_rule)

    # Removal only: enforce outlet limits after the last removal stage (eq. 22)
    # Chemical dosing will later introduce stage n_tp + 1
    def quality_lower_bound_rule(
        model,
        plant_id,
        quality,
    ):
        stage = p.removal_stage_count[plant_id, quality]
        return (
            model.l[plant_id, quality, stage]
            >= p.quality_lower_bound[quality] * model.plant_inflow[plant_id]
        )

    m.quality_lower_bound = pyo.Constraint(m.T, m.P, rule=quality_lower_bound_rule)

    def quality_upper_bound_rule(
        model,
        plant_id,
        quality,
    ):
        stage = p.removal_stage_count[plant_id, quality]
        return (
            model.l[plant_id, quality, stage]
            <= p.quality_upper_bound[quality] * model.plant_inflow[plant_id]
        )

    m.quality_upper_bound = pyo.Constraint(m.T, m.P, rule=quality_upper_bound_rule)


def set_objective(m: pyo.ConcreteModel, p: ModelParameters) -> None:
    """Add the total operating-cost minimisation objective.

    Parameters
    ----------
    m:
        Pyomo model containing the decision variables created by
        :func:`define_variables`.
    p:
        Canonical preprocessing output containing source and plant costs.

    Notes
    -----
    Source unit cost is charged on total source withdrawal ``a``. Treatment
    cost is charged on plant inflow ``b``. Fixed activation costs are charged
    through ``alpha`` and ``beta``. The link-activation variables ``gamma`` and
    ``delta`` have no direct objective term because the current parameter
    contract contains no link fixed costs.
    """
    source_withdrawal_cost = pyo.quicksum(
        p.source_unit_cost[source_id] * m.a[source_id] for source_id in m.S
    )

    source_activation_cost = pyo.quicksum(
        p.source_fixed_cost[source_id] * m.alpha[source_id] for source_id in m.S
    )

    plant_activation_cost = pyo.quicksum(
        p.plant_fixed_cost[plant_id] * m.beta[plant_id] for plant_id in m.T
    )

    plant_treatment_cost = pyo.quicksum(
        p.plant_unit_treatment_cost[plant_id] * m.b[source_id, plant_id]
        for source_id, plant_id in m.ST
    )

    # Cost of activating a removal process
    removal_activation_cost = pyo.quicksum(
        p.removal_fixed_cost[plant_id, process_id] * m.sigma[plant_id, process_id]
        for plant_id, process_id in m.TR
    )

    # Cost of the load removed by each process, for each quality parameter
    removal_load_cost = pyo.quicksum(
        p.removal_unit_cost[plant_id, process_id, quality]
        * m.e[plant_id, process_id, quality]
        for plant_id, process_id, quality in m.TRP
    )

    m.total_cost = pyo.Objective(
        expr=(
            source_withdrawal_cost
            + source_activation_cost
            + plant_activation_cost
            + plant_treatment_cost
            + removal_activation_cost
            + removal_load_cost
        ),
        sense=pyo.minimize,
    )


def build_model(p: ModelParameters) -> pyo.ConcreteModel:
    """Assemble and return the complete, unsolved AquaBlend model."""
    if p is None:
        raise TypeError("ModelParameters cannot be None.")

    model = pyo.ConcreteModel(name="aquablend")
    define_sets(model, p)
    define_variables(model)
    fix_unused_removal_activations(model, p)
    set_constraints(model, p)
    set_objective(model, p)
    return model


def solve(
    p: ModelParameters,
    tee: bool = False,
) -> tuple[pyo.ConcreteModel, object]:
    """Build and solve the complete AquaBlend model using HiGHS.

    Parameters
    ----------
    p:
        Validated formulation-ready model parameters.
    tee:
        When True, display the HiGHS solver log.

    Returns
    -------
    tuple
        The solved Pyomo model and the solver results object.

    Raises
    ------
    RuntimeError
        If the HiGHS solver is unavailable.
    """
    model = build_model(p)
    solver = pyo.SolverFactory(SOLVER)

    if not solver.available(exception_flag=False):
        raise RuntimeError(
            "HiGHS is unavailable. Install it using 'python -m pip install highspy'."
        )

    # Do not automatically load values from an infeasible or unbounded model.
    results = solver.solve(
        model,
        tee=tee,
        load_solutions=False,
    )

    termination = results.solver.termination_condition

    # Load variable values only when an optimal solution exists.
    if results.solver.status == SolverStatus.ok and termination in (
        TerminationCondition.optimal,
        TerminationCondition.feasible,
    ):
        model.solutions.load_from(results)

    return model, results
