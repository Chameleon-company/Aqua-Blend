import { describe, expect, it } from "vitest";
import { render, screen } from "@testing-library/react";
import { RunInputSnapshot } from "./RunInputSnapshot";
import type { MilpModelInputDto } from "@/types/run";

const INPUT: MilpModelInputDto = {
  id: "input-1",
  inputStatus: "resolved",
  inputContractVersion: "1.0",
  milpModelVersion: null,
  scenarioName: "Historical meeting 01",
  scenarioStatus: "ready",
  dataSourceType: "database",
  dataSourceView: null,
  allowEstimatedValues: true,
  failIfSourceMissingFromDatabase: true,
  failIfDailyAvailabilityMissing: true,
  failIfRequiredQualityValueMissing: true,
  failIfDemandMissing: true,
  sources: null,
  plants: null,
  demandZones: null,
  sourceToPlantLinks: null,
  plantToZoneLinks: null,
  qualityLimits: null,
  validationPolicy: null,
  frontendInputJson: {
    qualityProfileId: "profile-a",
    sources: [
      { sourceId: "source-1", name: "Bore Well 1", enabled: true, minWithdrawalOverrideMlPerDay: 10 },
      { sourceId: "source-2", name: "River Intake", enabled: false },
    ],
    plants: [
      { plantId: "plant-1", name: "Plant 1", enabled: true },
    ],
    demandZones: [
      { zoneId: "zone-1", name: "North", demandMlPerDay: 25 },
    ],
    networkOverrides: [
      { linkId: "link-1", kind: "source_plant_outage" },
    ],
  },
  canonicalInputJson: { should_not_render: true },
  sourceDataSnapshotJson: null,
  scenarioDataJson: null,
  modelParametersJson: null,
  solverConfigJson: null,
  canonicalInputHash: "secret-technical-hash",
  scenarioDataHash: null,
  modelParametersHash: null,
  inputHash: null,
  solverConfigHash: null,
  executionKey: null,
  scenarioDataSchemaVersion: "1",
  modelParametersSchemaVersion: "1",
  createdAt: "2026-01-01T00:00:00Z",
  resolvedAt: "2026-01-01T00:00:01Z",
};

describe("RunInputSnapshot", () => {
  it("renders the frozen input selections without technical snapshot details", () => {
    const { container } = render(<RunInputSnapshot input={INPUT} scenario={null} />);

    expect(screen.getByText("Historical meeting 01")).toBeInTheDocument();
    expect(screen.getByText("Bore Well 1")).toBeInTheDocument();
    expect(screen.getByText("River Intake")).toBeInTheDocument();
    expect(screen.getByText("Plant 1")).toBeInTheDocument();
    expect(screen.getByText("North")).toBeInTheDocument();
    expect(screen.getByText("Source-to-plant outage")).toBeInTheDocument();

    const text = container.textContent ?? "";
    expect(text).not.toContain("Validation Policy");
    expect(text).not.toContain("View run input snapshot");
    expect(text).not.toContain("secret-technical-hash");
    expect(text).not.toContain("should_not_render");
  });

  it("does not substitute a current scenario when historical input is missing", () => {
    render(
      <RunInputSnapshot
        input={null}
        scenario={{
          scenarioId: "current-scenario",
          scenarioName: "Current scenario name",
          description: "",
          sources: [],
          plants: [],
          demandZones: [],
          qualityProfileId: null,
          networkOverrides: [],
          status: "ready",
          validationIssues: [],
          createdAt: "2026-01-01T00:00:00Z",
          updatedAt: "2026-01-01T00:00:00Z",
        }}
      />,
    );

    expect(screen.getByText("Historical configuration unavailable")).toBeInTheDocument();
    expect(screen.queryByText("Current scenario name")).not.toBeInTheDocument();
  });
});
