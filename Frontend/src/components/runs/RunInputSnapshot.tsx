import { Card, CardHeader } from "@/components/ui/Card";
import { StatusPill } from "@/components/ui/StatusPill";
import { EmptyState } from "@/components/states/EmptyState";
import { formatMlPerDay, MISSING_VALUE } from "@/utils/formatters";
import { asArray, asRecord, pickBoolean, pickNumber, pickString } from "@/utils/jsonAccess";
import type { MilpModelInputDto } from "@/types/run";
import type { ScenarioDetail } from "@/types/scenario";

export interface RunInputSnapshotProps {
  input: MilpModelInputDto | null;
  scenario: ScenarioDetail | null;
}

function SectionCount({ enabled, total }: { enabled: number; total: number }) {
  return (
    <span className="text-xs text-ink-muted">
      {enabled} of {total} enabled
    </span>
  );
}

function ConfigurationRow({
  name,
  id,
  status,
  tone = "neutral",
  details,
}: {
  name: string;
  id?: string;
  status: string;
  tone?: "neutral" | "success" | "warning" | "danger";
  details?: string[];
}) {
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0">
        <p className="break-words text-sm font-medium text-ink">{name}</p>
        {id ? <p className="mt-0.5 font-mono text-xs text-ink-faint">{id}</p> : null}
        {details && details.length > 0 ? (
          <div className="mt-1 flex flex-wrap gap-x-3 gap-y-1">
            {details.map((detail) => (
              <span key={detail} className="text-xs text-ink-muted">{detail}</span>
            ))}
          </div>
        ) : null}
      </div>
      <StatusPill label={status} tone={tone} />
    </li>
  );
}

export function RunInputSnapshot({ input }: RunInputSnapshotProps) {
  if (!input) {
    return (
      <EmptyState
        title="Historical configuration unavailable"
        description="The original scenario configuration was not preserved for this run. Current scenario settings are intentionally not substituted."
      />
    );
  }

  const frontend = asRecord(input.frontendInputJson);
  const sources = asArray(frontend.sources).map(asRecord);
  const plants = asArray(frontend.plants).map(asRecord);
  const demandZones = asArray(frontend.demandZones).map(asRecord);
  const networkOverrides = asArray(frontend.networkOverrides).map(asRecord);
  const qualityProfileId = pickString(frontend, "qualityProfileId");
  const enabledSources = sources.filter((source) => pickBoolean(source, "enabled") === true).length;
  const enabledPlants = plants.filter((plant) => pickBoolean(plant, "enabled") === true).length;

  return (
    <div className="flex min-w-0 flex-col gap-4">
      <Card>
        <CardHeader
          title="Scenario Overview"
          description="Configuration saved when this optimisation run was created."
        />
        <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
          <div className="min-w-0">
            <dt className="text-xs font-medium text-ink-faint">Scenario</dt>
            <dd className="mt-1 break-words font-semibold text-ink">{input.scenarioName || MISSING_VALUE}</dd>
          </div>
          <div className="min-w-0">
            <dt className="text-xs font-medium text-ink-faint">Scenario status at run time</dt>
            <dd className="mt-1">
              {input.scenarioStatus ? (
                <StatusPill
                  label={input.scenarioStatus}
                  tone={input.scenarioStatus.toLowerCase() === "ready" ? "success" : "neutral"}
                />
              ) : MISSING_VALUE}
            </dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-ink-faint">Estimated source values</dt>
            <dd className="mt-1 font-medium text-ink">{input.allowEstimatedValues ? "Allowed" : "Not allowed"}</dd>
          </div>
          <div>
            <dt className="text-xs font-medium text-ink-faint">Quality profile</dt>
            <dd className="mt-1 break-words font-medium text-ink">{qualityProfileId ?? "Not specified"}</dd>
          </div>
        </dl>
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardHeader title="Water Sources" />
          <SectionCount enabled={enabledSources} total={sources.length} />
        </div>
        {sources.length === 0 ? (
          <p className="text-sm text-ink-muted">No source selections recorded.</p>
        ) : (
          <ul className="divide-y divide-border">
            {sources.map((source, index) => {
              const sourceId = pickString(source, "sourceId", "source_id");
              const name = pickString(source, "name", "sourceName", "source_name") ?? sourceId ?? `Source ${index + 1}`;
              const enabled = pickBoolean(source, "enabled");
              const forcedInactive = pickBoolean(source, "forcedInactive", "forced_inactive") === true;
              const details: string[] = [];
              const min = pickNumber(source, "minWithdrawalOverrideMlPerDay", "min_withdrawal_override_ml_per_day");
              const max = pickNumber(source, "maxWithdrawalOverrideMlPerDay", "max_withdrawal_override_ml_per_day");
              if (min !== null) details.push(`Minimum: ${formatMlPerDay(min)}`);
              if (max !== null) details.push(`Maximum: ${formatMlPerDay(max)}`);
              return (
                <ConfigurationRow
                  key={sourceId ?? `source-${index}`}
                  name={name}
                  id={sourceId ?? undefined}
                  status={forcedInactive ? "Forced inactive" : enabled === null ? "Status unavailable" : enabled ? "Enabled" : "Disabled"}
                  tone={forcedInactive ? "warning" : enabled === true ? "success" : "neutral"}
                  details={details}
                />
              );
            })}
          </ul>
        )}
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardHeader title="Treatment Plants" />
          <SectionCount enabled={enabledPlants} total={plants.length} />
        </div>
        {plants.length === 0 ? (
          <p className="text-sm text-ink-muted">No treatment plant selections recorded.</p>
        ) : (
          <ul className="divide-y divide-border">
            {plants.map((plant, index) => {
              const plantId = pickString(plant, "plantId", "plant_id");
              const name = pickString(plant, "name", "plantName", "plant_name") ?? plantId ?? `Plant ${index + 1}`;
              const enabled = pickBoolean(plant, "enabled");
              const details: string[] = [];
              const min = pickNumber(plant, "minCapacityOverrideMlPerDay", "min_capacity_override_ml_per_day");
              const max = pickNumber(plant, "maxCapacityOverrideMlPerDay", "max_capacity_override_ml_per_day");
              if (min !== null) details.push(`Minimum: ${formatMlPerDay(min)}`);
              if (max !== null) details.push(`Maximum: ${formatMlPerDay(max)}`);
              return (
                <ConfigurationRow
                  key={plantId ?? `plant-${index}`}
                  name={name}
                  id={plantId ?? undefined}
                  status={enabled === null ? "Status unavailable" : enabled ? "Enabled" : "Disabled"}
                  tone={enabled === true ? "success" : "neutral"}
                  details={details}
                />
              );
            })}
          </ul>
        )}
      </Card>

      <Card>
        <CardHeader title="Demand Zone Configuration" />
        {demandZones.length === 0 ? (
          <p className="text-sm text-ink-muted">No demand-zone selections recorded.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[280px] text-sm">
              <thead>
                <tr className="border-b border-border text-left text-xs text-ink-faint">
                  <th className="py-2 pr-3 font-medium">Demand zone</th>
                  <th className="py-2 text-right font-medium">Configured demand</th>
                </tr>
              </thead>
              <tbody>
                {demandZones.map((zone, index) => {
                  const zoneId = pickString(zone, "zoneId", "zone_id");
                  const name = pickString(zone, "name", "zoneName", "zone_name") ?? zoneId ?? `Zone ${index + 1}`;
                  const demand = pickNumber(zone, "demandMlPerDay", "demand_ml_per_day");
                  return (
                    <tr key={zoneId ?? `zone-${index}`} className="border-b border-border last:border-0">
                      <td className="py-3 pr-3">
                        <p className="font-medium text-ink">{name}</p>
                        {zoneId ? <p className="mt-0.5 font-mono text-xs text-ink-faint">{zoneId}</p> : null}
                      </td>
                      <td className="py-3 text-right font-semibold tabular-nums text-ink">{formatMlPerDay(demand)}</td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      <Card>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardHeader title="Network Configuration" />
          <span className="text-xs text-ink-muted">
            {networkOverrides.length} override{networkOverrides.length === 1 ? "" : "s"}
          </span>
        </div>
        {networkOverrides.length === 0 ? (
          <p className="text-sm text-ink-muted">
            Default network configuration was used. No outages or capacity overrides were applied.
          </p>
        ) : (
          <ul className="divide-y divide-border">
            {networkOverrides.map((override, index) => {
              const linkId = pickString(override, "linkId", "link_id");
              const kind = pickString(override, "kind") ?? "Network override";
              const capacity = pickNumber(override, "capacityOverrideMlPerDay", "capacity_override_ml_per_day");
              const readableKind: Record<string, string> = {
                source_plant_outage: "Source-to-plant outage",
                plant_zone_outage: "Plant-to-zone outage",
                capacity_override: "Capacity override",
              };
              return (
                <li key={linkId ?? `override-${index}`} className="flex flex-wrap items-center justify-between gap-3 py-3">
                  <div className="min-w-0">
                    <p className="text-sm font-medium text-ink">{readableKind[kind] ?? kind.replace(/_/g, " ")}</p>
                    {linkId ? <p className="mt-0.5 font-mono text-xs text-ink-faint">{linkId}</p> : null}
                    {capacity !== null ? <p className="mt-1 text-xs text-ink-muted">Capacity: {formatMlPerDay(capacity)}</p> : null}
                  </div>
                  <StatusPill label="Applied" tone="warning" />
                </li>
              );
            })}
          </ul>
        )}
      </Card>

      <p className="text-xs leading-relaxed text-ink-faint">
        This configuration represents the saved inputs used for this run.
        Changes made to the scenario afterwards do not alter this historical configuration.
      </p>
    </div>
  );
}
