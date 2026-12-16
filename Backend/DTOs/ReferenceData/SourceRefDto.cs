using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;

namespace AquaBlend.DTOs.ReferenceData;

public class SourceQualityDto
{
    // The ranges below only apply when a source is written (POST/PUT /api/sources);
    // responses are not validated.
    [JsonPropertyName("pH")]
    [Range(0.0, 14.0, ErrorMessage = "pH must be between 0 and 14.")]
    public double? PH { get; set; }

    [Range(0.0, double.MaxValue, ErrorMessage = "Alkalinity must be 0 or more.")]
    public double? AlkalinityMgPerLCaCO3 { get; set; }

    [Range(0.0, double.MaxValue, ErrorMessage = "Turbidity must be 0 or more.")]
    public double? TurbidityNtu { get; set; }
}

public class SourceRefDto
{
    public string SourceId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public string? SourceType { get; set; }
    public string? AvailabilityStatus { get; set; }
    public bool? ModelReady { get; set; }
    public double? DefaultMinWithdrawalMlPerDay { get; set; }
    public double? DefaultMaxWithdrawalMlPerDay { get; set; }
    public decimal? Cost { get; set; }
    public SourceQualityDto? Quality { get; set; }
    public bool? IsEstimated { get; set; }
    public string? Provenance { get; set; }
}
