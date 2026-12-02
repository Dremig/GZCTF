using System.ComponentModel.DataAnnotations;
using Microsoft.EntityFrameworkCore;

namespace GZCTF.Models.Data;

/// <summary>
/// One immutable version of a Game settlement unit.
/// </summary>
[Index(nameof(RunId), nameof(RoundId), nameof(Revision), IsUnique = true)]
[Index(nameof(RunId), nameof(RoundId))]
public class KoHGameReport
{
    [Key]
    public long Id { get; set; }

    [Required]
    public Guid RunId { get; set; }

    public KoHGameRun Run { get; set; } = null!;

    [Required]
    [MaxLength(64)]
    public string RoundId { get; set; } = string.Empty;

    [Required]
    public int Revision { get; set; }

    /// <summary>
    /// Canonical, participation-ordered results including converted fixed-point scores.
    /// </summary>
    [Required]
    public string ResultsJson { get; set; } = string.Empty;

    [Required]
    [MaxLength(64)]
    public string ContentHash { get; set; } = string.Empty;

    public DateTimeOffset AcceptedAt { get; set; } = DateTimeOffset.UtcNow;
}
