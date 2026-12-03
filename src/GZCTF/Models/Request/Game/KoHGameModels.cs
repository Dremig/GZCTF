using System.ComponentModel.DataAnnotations;
using System.Text.Json.Serialization;
using GZCTF.Models;

namespace GZCTF.Models.Request.Game;

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public class KoHTeamVerificationRequest
{
    [Required]
    [MinLength(1)]
    [MaxLength(Limits.MaxKoHTeamTokenLength)]
    public string TeamToken { get; set; } = string.Empty;
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public class KoHGameReportRequest : IValidatableObject
{
    [Range(1, int.MaxValue)]
    public int Revision { get; set; }

    [Required]
    public List<KoHGameReportItem>? Results { get; set; }

    public IEnumerable<ValidationResult> Validate(ValidationContext validationContext)
    {
        if (Results is { Count: > Limits.MaxKoHGameReportResults })
            yield return new ValidationResult(
                $"A settlement unit cannot contain more than {Limits.MaxKoHGameReportResults} results.",
                [nameof(Results)]);
    }
}

[JsonUnmappedMemberHandling(JsonUnmappedMemberHandling.Disallow)]
public class KoHGameReportItem
{
    [Range(1, int.MaxValue)]
    public int ParticipationId { get; set; }

    [Range(1, int.MaxValue)]
    public int? Rank { get; set; }

    public decimal? Score { get; set; }
}

public record KoHTeamVerificationModel(int ParticipationId, int TeamId, string TeamName, int? DivisionId);

public record KoHGameReportResponse(string RoundId, int Revision, string Status);

public record KoHGameError(string Code, int? CurrentRevision = null);

public class KoHGameScoredResult
{
    [JsonPropertyName("participationId")]
    public int ParticipationId { get; set; }

    [JsonPropertyName("rank")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public int? Rank { get; set; }

    [JsonPropertyName("score")]
    [JsonIgnore(Condition = JsonIgnoreCondition.WhenWritingNull)]
    public decimal? Score { get; set; }

    [JsonPropertyName("points")]
    public decimal Points { get; set; }
}

public class KoHGameRunModel
{
    public Guid RunId { get; set; }
    public bool IsCurrent { get; set; }
    public bool ReporterRevoked { get; set; }
    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? LastReportAt { get; set; }
    public int ReportCount { get; set; }
    public string? ContainerEntry { get; set; }
    public KoHGameResultType ResultType { get; set; }
    public KoHGameSettlement Settlement { get; set; }
    public decimal HighPoints { get; set; }
    public decimal LowPoints { get; set; }
    public decimal Decay { get; set; }
    public int? RankLimit { get; set; }
}

public class KoHGameReportVersionModel
{
    public string RoundId { get; set; } = string.Empty;
    public int Revision { get; set; }
    public bool Effective { get; set; }
    public DateTimeOffset AcceptedAt { get; set; }
    public List<KoHGameScoredResult> Results { get; set; } = [];
}

public class KoHGameAdminModel
{
    public int ChallengeId { get; set; }
    public KoHGameRunModel? CurrentRun { get; set; }
    public List<KoHGameRunModel> Runs { get; set; } = [];
    public List<KoHGameReportVersionModel> Reports { get; set; } = [];
}

public record KoHGameCredentialModel(Guid RunId, string ReporterToken);

public class KoHGameRoundScoreModel
{
    public string RoundId { get; set; } = string.Empty;
    public int Revision { get; set; }
    public decimal Points { get; set; }
    public DateTimeOffset AcceptedAt { get; set; }
}

public class KoHGameChallengeModel
{
    public int ChallengeId { get; set; }
    public string? Entry { get; set; }
    public string TeamToken { get; set; } = string.Empty;
    public decimal Score { get; set; }
    public DateTimeOffset? LastReportAt { get; set; }
    public KoHGameResultType? ResultType { get; set; }
    public KoHGameSettlement? Settlement { get; set; }
    public List<KoHGameRoundScoreModel> Rounds { get; set; } = [];
}
