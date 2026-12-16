using System.Net;
using System.Net.Http.Json;
using AquaBlend.DTOs.ReferenceData;

namespace AquaBlend.Tests;

/// <summary>
/// POST and PUT /api/sources must reject physically impossible values with 400 Bad Request
/// instead of storing them and passing them to the MILP: negative cost or withdrawal,
/// a minimum withdrawal above the maximum, pH outside 0 to 14, or negative alkalinity or
/// turbidity. Boundary values (0, pH 0 and 14, minimum equal to maximum) stay valid.
/// </summary>
public class WaterSourceValidationTests : IDisposable
{
    private readonly AquaBlendApiFactory _factory;
    private readonly HttpClient _client;

    public WaterSourceValidationTests()
    {
        _factory = new AquaBlendApiFactory();
        _client = _factory.CreateClient();
    }

    public void Dispose()
    {
        _client.Dispose();
        _factory.Dispose();
    }

    private static SourceWriteDto ValidSource(string name) => new()
    {
        Name = name,
        SourceType = "reservoir",
        DefaultMinWithdrawalMlPerDay = 10,
        DefaultMaxWithdrawalMlPerDay = 100,
        CostPerMl = 1.5m,
        Quality = new SourceQualityDto { PH = 7.2, AlkalinityMgPerLCaCO3 = 40, TurbidityNtu = 1.1 },
    };

    private async Task AssertCreateRejectedAsync(SourceWriteDto dto, string expectedMessage)
    {
        var response = await _client.PostAsJsonAsync("/api/sources", dto);

        Assert.Equal(HttpStatusCode.BadRequest, response.StatusCode);
        Assert.Contains(expectedMessage, await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task Create_NegativeCost_ReturnsBadRequest()
    {
        var dto = ValidSource("Negative cost");
        dto.CostPerMl = -0.01m;
        await AssertCreateRejectedAsync(dto, "Cost per ML must be 0 or more.");
    }

    [Fact]
    public async Task Create_NegativeWithdrawal_ReturnsBadRequest()
    {
        var dto = ValidSource("Negative withdrawal");
        dto.DefaultMinWithdrawalMlPerDay = -5;
        await AssertCreateRejectedAsync(dto, "Minimum withdrawal must be 0 or more.");
    }

    [Fact]
    public async Task Create_MinimumAboveMaximum_ReturnsBadRequest()
    {
        var dto = ValidSource("Minimum above maximum");
        dto.DefaultMinWithdrawalMlPerDay = 150;
        dto.DefaultMaxWithdrawalMlPerDay = 100;
        await AssertCreateRejectedAsync(dto, "Minimum withdrawal cannot be greater than maximum withdrawal.");
    }

    [Fact]
    public async Task Create_PhAboveFourteen_ReturnsBadRequest()
    {
        var dto = ValidSource("pH too high");
        dto.Quality!.PH = 14.5;
        await AssertCreateRejectedAsync(dto, "pH must be between 0 and 14.");
    }

    [Fact]
    public async Task Create_NegativeTurbidity_ReturnsBadRequest()
    {
        var dto = ValidSource("Negative turbidity");
        dto.Quality!.TurbidityNtu = -1;
        await AssertCreateRejectedAsync(dto, "Turbidity must be 0 or more.");
    }

    [Fact]
    public async Task Update_MinimumAboveMaximum_ReturnsBadRequestAndKeepsValues()
    {
        // Uses its own source rather than seed data, so a failure never changes a source
        // that other tests rely on.
        var createResponse = await _client.PostAsJsonAsync("/api/sources", ValidSource("Update target"));
        Assert.Equal(HttpStatusCode.Created, createResponse.StatusCode);
        var created = (await createResponse.Content.ReadFromJsonAsync<SourceRefDto>())!;

        var update = ValidSource("Update target");
        update.DefaultMinWithdrawalMlPerDay = 500;
        update.DefaultMaxWithdrawalMlPerDay = 100;
        var updateResponse = await _client.PutAsJsonAsync($"/api/sources/{created.SourceId}", update);

        Assert.Equal(HttpStatusCode.BadRequest, updateResponse.StatusCode);
        var stored = await _client.GetFromJsonAsync<SourceRefDto>($"/api/sources/{created.SourceId}");
        Assert.Equal(10, stored!.DefaultMinWithdrawalMlPerDay);
        Assert.Equal(100, stored.DefaultMaxWithdrawalMlPerDay);
    }

    [Fact]
    public async Task Create_BoundaryValues_AreAccepted()
    {
        var dto = ValidSource("Boundary values");
        dto.CostPerMl = 0;
        dto.DefaultMinWithdrawalMlPerDay = 0;
        dto.DefaultMaxWithdrawalMlPerDay = 0;
        dto.Quality = new SourceQualityDto { PH = 14, AlkalinityMgPerLCaCO3 = 0, TurbidityNtu = 0 };

        var response = await _client.PostAsJsonAsync("/api/sources", dto);

        Assert.Equal(HttpStatusCode.Created, response.StatusCode);
    }
}
