using AquaBlend.Data;
using AquaBlend.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace AquaBlend.Tests;

/// <summary>
/// Each AquaBlendApiFactory sets its own InMemoryDatabaseName (a new GUID), so every test
/// class should get its own seeded database. This guards that: if the name stops being
/// applied, all test classes fall back to one shared database and tests start breaking
/// each other depending on the order they run in.
/// </summary>
public class TestDatabaseIsolationTests
{
    private const string MarkerSourceId = "SRC_ISOLATION_CHECK";

    [Fact]
    public async Task EachFactory_GetsItsOwnSeededInMemoryDatabase()
    {
        using var factoryA = new AquaBlendApiFactory();
        using var factoryB = new AquaBlendApiFactory();
        // Creating a client starts the host, which runs Program.cs's startup seeding.
        using var clientA = factoryA.CreateClient();
        using var clientB = factoryB.CreateClient();

        using var scopeA = factoryA.Services.CreateScope();
        using var scopeB = factoryB.Services.CreateScope();
        var dbA = scopeA.ServiceProvider.GetRequiredService<AquaBlendDbContext>();
        var dbB = scopeB.ServiceProvider.GetRequiredService<AquaBlendDbContext>();

        try
        {
            dbA.WaterSources.Add(new WaterSource
            {
                ExternalId = MarkerSourceId,
                Name = "Isolation check",
                SourceType = "reservoir",
            });
            await dbA.SaveChangesAsync();

            // Both databases are seeded...
            Assert.True(await dbA.WaterSources.AnyAsync(s => s.ExternalId == "SRC_001"));
            Assert.True(await dbB.WaterSources.AnyAsync(s => s.ExternalId == "SRC_001"));

            // ...but a row added through factory A is not visible through factory B.
            Assert.False(await dbB.WaterSources.AnyAsync(s => s.ExternalId == MarkerSourceId));
        }
        finally
        {
            // If the databases are shared (the bug), don't leave the marker row behind.
            dbA.WaterSources.RemoveRange(dbA.WaterSources.Where(s => s.ExternalId == MarkerSourceId));
            await dbA.SaveChangesAsync();
        }
    }
}
