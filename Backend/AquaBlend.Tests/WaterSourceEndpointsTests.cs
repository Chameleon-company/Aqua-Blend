using System.Net;
using System.Net.Http.Json;
using AquaBlend.Data;
using AquaBlend.DTOs.ReferenceData;
using AquaBlend.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace AquaBlend.Tests;

/// <summary>
/// DELETE /api/sources/{id}. A source that plants are linked to, or that saved scenarios
/// still use, must not be deleted: the plant links use DeleteBehavior.Restrict (a generic
/// 500 on PostgreSQL), and scenarios would fail with a 422 the next time they are saved.
/// Both cases should return a clear 409 and leave the source in place.
///
/// Each test class has its own in-memory database (#91). These tests still never touch seed
/// data: each creates its own source, link or scenario and removes everything it added in a
/// finally block, even if an assertion fails.
/// </summary>
public class WaterSourceEndpointsTests : IDisposable
{
    private readonly AquaBlendApiFactory _factory;
    private readonly HttpClient _client;

    public WaterSourceEndpointsTests()
    {
        _factory = new AquaBlendApiFactory();
        _client = _factory.CreateClient();
    }

    public void Dispose()
    {
        _client.Dispose();
        _factory.Dispose();
    }

    private async Task<SourceRefDto> CreateSourceAsync(string name)
    {
        var response = await _client.PostAsJsonAsync("/api/sources", new SourceWriteDto
        {
            Name = name,
            SourceType = "reservoir",
        });
        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
        return (await response.Content.ReadFromJsonAsync<SourceRefDto>())!;
    }

    private async Task WithDbAsync(Func<AquaBlendDbContext, Task> action)
    {
        using var scope = _factory.Services.CreateScope();
        var db = scope.ServiceProvider.GetRequiredService<AquaBlendDbContext>();
        await action(db);
    }

    /// <summary>Removes the test's rows (whichever still exist), in dependency order.</summary>
    private Task CleanUpAsync(string sourceId, string? linkId = null, string? scenarioId = null) =>
        WithDbAsync(async db =>
        {
            if (linkId is not null)
                db.SourcePlantLinks.RemoveRange(db.SourcePlantLinks.Where(l => l.ExternalId == linkId));
            if (scenarioId is not null)
                db.Scenarios.RemoveRange(db.Scenarios.Where(s => s.ExternalId == scenarioId));
            db.WaterSources.RemoveRange(db.WaterSources.Where(s => s.ExternalId == sourceId));
            await db.SaveChangesAsync();
        });

    [Fact]
    public async Task Delete_UnusedSource_RemovesSource()
    {
        var source = await CreateSourceAsync("Unused Source");
        try
        {
            var deleteResponse = await _client.DeleteAsync($"/api/sources/{source.SourceId}");

            Assert.Equal(HttpStatusCode.NoContent, deleteResponse.StatusCode);
            var getResponse = await _client.GetAsync($"/api/sources/{source.SourceId}");
            Assert.Equal(HttpStatusCode.NotFound, getResponse.StatusCode);
        }
        finally
        {
            await CleanUpAsync(source.SourceId);
        }
    }

    [Fact]
    public async Task Delete_SourceLinkedToPlant_ReturnsConflictAndKeepsSource()
    {
        const string linkId = "LINK-TEST-M4";
        var source = await CreateSourceAsync("Source Linked To A Plant");
        try
        {
            await WithDbAsync(async db =>
            {
                var sourceRow = await db.WaterSources.SingleAsync(s => s.ExternalId == source.SourceId);
                var plant = await db.Plants.SingleAsync(p => p.ExternalId == "PLANT_001");
                db.SourcePlantLinks.Add(new SourcePlantLink
                {
                    ExternalId = linkId,
                    SourceId = sourceRow.Id,
                    PlantId = plant.Id,
                });
                await db.SaveChangesAsync();
            });

            var deleteResponse = await _client.DeleteAsync($"/api/sources/{source.SourceId}");

            Assert.Equal(HttpStatusCode.Conflict, deleteResponse.StatusCode);
            Assert.Contains("SOURCE_IN_USE", await deleteResponse.Content.ReadAsStringAsync());
            var getResponse = await _client.GetAsync($"/api/sources/{source.SourceId}");
            Assert.Equal(HttpStatusCode.OK, getResponse.StatusCode);
        }
        finally
        {
            await CleanUpAsync(source.SourceId, linkId: linkId);
        }
    }

    [Fact]
    public async Task Delete_SourceUsedByScenario_ReturnsConflictAndKeepsSource()
    {
        // A new source has no plant links, so only the scenario reference can block it.
        const string scenarioId = "SCN-TEST-M4";
        var source = await CreateSourceAsync("Source In A Scenario");
        try
        {
            await WithDbAsync(async db =>
            {
                db.Scenarios.Add(new Scenario
                {
                    ExternalId = scenarioId,
                    Status = "draft",
                    FormStateJson = $"{{\"sources\":[{{\"source_id\":\"{source.SourceId}\",\"enabled\":true}}]}}",
                    ValidationIssuesJson = "[]",
                });
                await db.SaveChangesAsync();
            });

            var deleteResponse = await _client.DeleteAsync($"/api/sources/{source.SourceId}");

            Assert.Equal(HttpStatusCode.Conflict, deleteResponse.StatusCode);
            var body = await deleteResponse.Content.ReadAsStringAsync();
            Assert.Contains("SOURCE_IN_USE", body);
            Assert.Contains(scenarioId, body);
            var getResponse = await _client.GetAsync($"/api/sources/{source.SourceId}");
            Assert.Equal(HttpStatusCode.OK, getResponse.StatusCode);
        }
        finally
        {
            await CleanUpAsync(source.SourceId, scenarioId: scenarioId);
        }
    }

    [Fact]
    public async Task Delete_SourceUsedByLegacyFormatScenario_ReturnsConflictAndKeepsSource()
    {
        // Older scenarios were stored in the frontend's camelCase form-state format, where the
        // key is "sourceId" rather than "source_id" (see ScenarioJsonAdapter). Those scenarios
        // still use the source, so the delete must be blocked for them too.
        const string scenarioId = "SCN-TEST-M4-LEGACY";
        var source = await CreateSourceAsync("Source In A Legacy Scenario");
        try
        {
            await WithDbAsync(async db =>
            {
                db.Scenarios.Add(new Scenario
                {
                    ExternalId = scenarioId,
                    Status = "draft",
                    FormStateJson = $"{{\"scenarioName\":\"Legacy scenario\",\"sources\":[{{\"sourceId\":\"{source.SourceId}\",\"enabled\":true}}]}}",
                    ValidationIssuesJson = "[]",
                });
                await db.SaveChangesAsync();
            });

            var deleteResponse = await _client.DeleteAsync($"/api/sources/{source.SourceId}");

            Assert.Equal(HttpStatusCode.Conflict, deleteResponse.StatusCode);
            var body = await deleteResponse.Content.ReadAsStringAsync();
            Assert.Contains("SOURCE_IN_USE", body);
            Assert.Contains(scenarioId, body);
            var getResponse = await _client.GetAsync($"/api/sources/{source.SourceId}");
            Assert.Equal(HttpStatusCode.OK, getResponse.StatusCode);
        }
        finally
        {
            await CleanUpAsync(source.SourceId, scenarioId: scenarioId);
        }
    }
}
