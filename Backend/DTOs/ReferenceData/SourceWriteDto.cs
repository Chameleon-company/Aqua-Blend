using System.ComponentModel.DataAnnotations;

namespace AquaBlend.DTOs.ReferenceData;

/// <summary>Request body for POST/PUT /api/sources.</summary>
/// <remarks>
/// Values that are physically impossible (negative cost or withdrawal, a minimum above the
/// maximum) are rejected with 400 here, so they never reach the database or the MILP.
/// </remarks>
public class SourceWriteDto : IValidatableObject
{
    [Required]
    [RegularExpression(@".*\S.*", ErrorMessage = "Name cannot contain only whitespace.")]
    [MaxLength(100)]
    public string Name { get; set; } = string.Empty;

    [Required]
    [RegularExpression(@".*\S.*", ErrorMessage = "SourceType cannot contain only whitespace.")]
    [MaxLength(50)]
    public string SourceType { get; set; } = string.Empty;

    [MaxLength(50)]
    public string AvailabilityStatus { get; set; } = "available";

    public bool ModelReady { get; set; } = true;

    [Range(0.0, double.MaxValue, ErrorMessage = "Minimum withdrawal must be 0 or more.")]
    public double? DefaultMinWithdrawalMlPerDay { get; set; }

    [Range(0.0, double.MaxValue, ErrorMessage = "Maximum withdrawal must be 0 or more.")]
    public double? DefaultMaxWithdrawalMlPerDay { get; set; }

    [Range(typeof(decimal), "0", "79228162514264337593543950335", ErrorMessage = "Cost per ML must be 0 or more.")]
    public decimal? CostPerMl { get; set; }

    public SourceQualityDto? Quality { get; set; }
    public bool IsEstimated { get; set; }

    [MaxLength(200)]
    public string? Provenance { get; set; }

    /// <summary>Cross-field rule; runs after the single-field rules above pass.</summary>
    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (DefaultMinWithdrawalMlPerDay is { } min
            && DefaultMaxWithdrawalMlPerDay is { } max
            && min > max)
        {
            yield return new ValidationResult(
                "Minimum withdrawal cannot be greater than maximum withdrawal.",
                new[] { nameof(DefaultMinWithdrawalMlPerDay), nameof(DefaultMaxWithdrawalMlPerDay) });
        }
    }
}
