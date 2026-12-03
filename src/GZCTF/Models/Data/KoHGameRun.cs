using System.ComponentModel.DataAnnotations;
using Microsoft.EntityFrameworkCore;

namespace GZCTF.Models.Data;

/// <summary>
/// A scoring run and its immutable Game rules. Replacing a run archives its reports.
/// </summary>
[Index(nameof(ReporterTokenHash), IsUnique = true)]
[Index(nameof(ChallengeId))]
public class KoHGameRun
{
    public const int CurrentScoringVersion = 1;

    [Key]
    public Guid Id { get; set; } = Guid.NewGuid();

    [Required]
    public int ChallengeId { get; set; }

    public GameChallenge Challenge { get; set; } = null!;

    public int ScoringVersion { get; set; } = CurrentScoringVersion;

    public KoHGameResultType ResultType { get; set; }

    public KoHGameSettlement Settlement { get; set; }

    public decimal HighPoints { get; set; }

    public decimal LowPoints { get; set; }

    public decimal Decay { get; set; }

    public int? RankLimit { get; set; }

    [Required]
    [MaxLength(64)]
    public string ReporterTokenHash { get; set; } = string.Empty;

    [Required]
    public string ProtectedReporterToken { get; set; } = string.Empty;

    public DateTimeOffset CreatedAt { get; set; } = DateTimeOffset.UtcNow;

    public DateTimeOffset ReporterUpdatedAt { get; set; } = DateTimeOffset.UtcNow;

    public DateTimeOffset? ReporterRevokedAt { get; set; }

    public DateTimeOffset? ReplacedAt { get; set; }

    public DateTimeOffset? InjectedDeadlineUtc { get; set; }

    /// <summary>
    /// When the archived run's credential and persistent volume were deleted.
    /// </summary>
    public DateTimeOffset? ResourcesDeletedAt { get; set; }

    public Guid? ContainerId { get; set; }

    public Container? Container { get; set; }
}
