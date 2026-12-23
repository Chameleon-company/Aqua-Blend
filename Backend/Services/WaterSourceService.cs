using System.Text.Json;
using AquaBlend.Data;
using AquaBlend.DTOs.ReferenceData;
using AquaBlend.Entities;
using AquaBlend.Exceptions;
using Microsoft.EntityFrameworkCore;

namespace AquaBlend.Services;

public class WaterSourceService
{
    private readonly AquaBlendDbContext _context;

    public WaterSourceService(AquaBlendDbContext context)
    {
        _context = context;
    }

    public async Task<List<SourceRefDto>> GetAllAsync(SourceFiltersDto? filters = null)
    {
        var query = _context.WaterSources.AsNoTracking().AsQueryable();

        if (!string.IsNullOrWhiteSpace(filters?.SourceType))
            query = query.Where(s => s.SourceType == filters.SourceType);

        if (!string.IsNullOrWhiteSpace(filters?.Availability))
            query = query.Where(s => s.AvailabilityStatus == filters.Availability);

        if (filters?.ModelReady is { } modelReady)
            query = query.Where(s => s.ModelReady == modelReady);

        if (filters?.EstimatedOrMeasured is "estimated")
            query = query.Where(s => s.IsEstimated);
        else if (filters?.EstimatedOrMeasured is "measured")
            query = query.Where(s => !s.IsEstimated);

        var sources = await query.OrderBy(s => s.Name).ToListAsync();
        return sources.Select(ToDto).ToList();
    }

    public async Task<SourceRefDto?> GetByExternalIdAsync(string sourceId)
    {
        var source = await _context.WaterSources
            .AsNoTracking()
            .FirstOrDefaultAsync(s => s.ExternalId == sourceId);

        return source is null ? null : ToDto(source);
    }

    public async Task<SourceRefDto> CreateAsync(SourceWriteDto dto)
    {
        var source = new WaterSource
        {
            Name = dto.Name.Trim(),
            SourceType = dto.SourceType.Trim(),
            AvailabilityStatus = dto.AvailabilityStatus.Trim(),
            ModelReady = dto.ModelReady,
            DefaultMinWithdrawalMlPerDay = dto.DefaultMinWithdrawalMlPerDay,
            DefaultMaxWithdrawalMlPerDay = dto.DefaultMaxWithdrawalMlPerDay,
            CostPerMl = dto.CostPerMl,
            QualityPH = dto.Quality?.PH,
            QualityAlkalinityMgPerLCaCO3 = dto.Quality?.AlkalinityMgPerLCaCO3,
            QualityTurbidityNtu = dto.Quality?.TurbidityNtu,
            IsEstimated = dto.IsEstimated,
            Provenance = dto.Provenance,
        };

        // Two saves (one for the database Id, one for the ExternalId) in one transaction,
        // so a blank ExternalId is never committed. ExternalId is unique: without this,
        // two sources created at the same moment can both briefly hold "" and the second
        // insert fails. Same pattern as RunService.CreateRunAsync.
        var isRelational = _context.Database.IsRelational();
        var transaction = isRelational ? await _context.Database.BeginTransactionAsync() : null;

        try
        {
            _context.WaterSources.Add(source);
            await _context.SaveChangesAsync();

            source.ExternalId = $"SRC_{source.Id:D3}";
            await _context.SaveChangesAsync();

            if (transaction is not null)
            {
                await transaction.CommitAsync();
            }
        }
        catch
        {
            if (transaction is not null)
            {
                await transaction.RollbackAsync();
            }
            else if (source.Id != 0)
            {
                // Non-relational (test) provider: Rollback does not undo SaveChanges,
                // so remove the partly created row explicitly.
                _context.WaterSources.Remove(source);
                await _context.SaveChangesAsync();
            }

            throw;
        }
        finally
        {
            transaction?.Dispose();
        }

        return ToDto(source);
    }

    public async Task<bool> UpdateAsync(string sourceId, SourceWriteDto dto)
    {
        var source = await _context.WaterSources.FirstOrDefaultAsync(s => s.ExternalId == sourceId);
        if (source is null) return false;

        source.Name = dto.Name.Trim();
        source.SourceType = dto.SourceType.Trim();
        source.AvailabilityStatus = dto.AvailabilityStatus.Trim();
        source.ModelReady = dto.ModelReady;
        source.DefaultMinWithdrawalMlPerDay = dto.DefaultMinWithdrawalMlPerDay;
        source.DefaultMaxWithdrawalMlPerDay = dto.DefaultMaxWithdrawalMlPerDay;
        source.CostPerMl = dto.CostPerMl;
        source.QualityPH = dto.Quality?.PH;
        source.QualityAlkalinityMgPerLCaCO3 = dto.Quality?.AlkalinityMgPerLCaCO3;
        source.QualityTurbidityNtu = dto.Quality?.TurbidityNtu;
        source.IsEstimated = dto.IsEstimated;
        source.Provenance = dto.Provenance;

        await _context.SaveChangesAsync();
        return true;
    }

    public async Task<bool> DeleteAsync(string sourceId)
    {
        var source = await _context.WaterSources.FirstOrDefaultAsync(s => s.ExternalId == sourceId);
        if (source is null) return false;

        // Plant links reference the source with DeleteBehavior.Restrict, so the database
        // would reject this delete with a generic 500. Saved scenarios reference it by ID
        // inside their JSON, so deleting it would make them fail (422) on their next save.
        // Check both first and return a clear 409 instead.
        var linkCount = await _context.SourcePlantLinks.CountAsync(l => l.SourceId == source.Id);
        if (linkCount > 0)
        {
            throw new ConflictApiException(
                "SOURCE_IN_USE",
                $"Water source '{sourceId}' can't be deleted because {linkCount} plant link(s) use it. Remove those links first.");
        }

        var scenarioIds = await FindScenariosUsingSourceAsync(source.ExternalId);
        if (scenarioIds.Count > 0)
        {
            throw new ConflictApiException(
                "SOURCE_IN_USE",
                $"Water source '{sourceId}' can't be deleted because these scenarios use it: {string.Join(", ", scenarioIds)}. " +
                "Remove it from those scenarios first.");
        }

        _context.WaterSources.Remove(source);
        await _context.SaveChangesAsync();
        return true;
    }

    /// <summary>
    /// Scenario IDs whose stored JSON references <paramref name="sourceId"/>. Two formats are
    /// stored (see ScenarioJsonAdapter): canonical documents use "source_id", and older rows
    /// saved in the frontend's camelCase form-state format use "sourceId". Both are checked
    /// until those older rows are migrated (backlog tasks 83 to 86, unify the naming).
    /// FormStateJson is jsonb, and PostgreSQL re-formats jsonb text, so a SQL text search is
    /// not reliable. Scenarios are few, so the JSON is parsed here instead, which behaves
    /// the same on PostgreSQL and the in-memory test provider.
    /// </summary>
    private async Task<List<string>> FindScenariosUsingSourceAsync(string sourceId)
    {
        var scenarios = await _context.Scenarios
            .AsNoTracking()
            .Select(s => new { s.ExternalId, s.FormStateJson })
            .ToListAsync();

        var matches = new List<string>();
        foreach (var scenario in scenarios)
        {
            try
            {
                using var doc = JsonDocument.Parse(scenario.FormStateJson);
                if (ContainsSourceId(doc.RootElement, sourceId))
                {
                    matches.Add(scenario.ExternalId);
                }
            }
            catch (JsonException)
            {
                // A scenario with unreadable JSON can't reference the source in a usable
                // way; skip it rather than block the delete.
            }
        }

        return matches;
    }

    private static bool ContainsSourceId(JsonElement element, string sourceId)
    {
        switch (element.ValueKind)
        {
            case JsonValueKind.Object:
                foreach (var property in element.EnumerateObject())
                {
                    if ((property.Name == "source_id" || property.Name == "sourceId")
                        && property.Value.ValueKind == JsonValueKind.String
                        && property.Value.GetString() == sourceId)
                    {
                        return true;
                    }

                    if (ContainsSourceId(property.Value, sourceId)) return true;
                }
                return false;

            case JsonValueKind.Array:
                foreach (var item in element.EnumerateArray())
                {
                    if (ContainsSourceId(item, sourceId)) return true;
                }
                return false;

            default:
                return false;
        }
    }

    private static SourceRefDto ToDto(WaterSource source) => new()
    {
        SourceId = source.ExternalId,
        Name = source.Name,
        SourceType = source.SourceType,
        AvailabilityStatus = source.AvailabilityStatus,
        ModelReady = source.ModelReady,
        DefaultMinWithdrawalMlPerDay = source.DefaultMinWithdrawalMlPerDay,
        DefaultMaxWithdrawalMlPerDay = source.DefaultMaxWithdrawalMlPerDay,
        Cost = source.CostPerMl,
        Quality = new SourceQualityDto
        {
            PH = source.QualityPH,
            AlkalinityMgPerLCaCO3 = source.QualityAlkalinityMgPerLCaCO3,
            TurbidityNtu = source.QualityTurbidityNtu,
        },
        IsEstimated = source.IsEstimated,
        Provenance = source.Provenance,
    };
}
