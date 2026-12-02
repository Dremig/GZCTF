using System.ComponentModel.DataAnnotations;
using MemoryPack;

namespace GZCTF.Models.Request.Game;

/// <summary>
/// The caller's control token for the current refresh window
/// </summary>
public class KoHTokenModel
{
    /// <summary>
    /// The anchor round the token belongs to, 0 before the first round
    /// </summary>
    [Required]
    public int Round { get; set; }

    /// <summary>
    /// The exact value to write into /koh/king, null when not available
    /// </summary>
    public string? Token { get; set; }

    /// <summary>
    /// ready, warmup (no round yet) or no-token (the team joined after the window was minted)
    /// </summary>
    [Required]
    public string Status { get; set; } = "warmup";
}

/// <summary>
/// Current state of one hill, as seen by a participating team
/// </summary>
public class KoHHillStateModel
{
    [Required]
    public int ChallengeId { get; set; }

    [Required]
    public string Title { get; set; } = string.Empty;

    /// <summary>
    /// The round of the last scored result
    /// </summary>
    [Required]
    public int Round { get; set; }

    public string? HolderTeamName { get; set; }

    /// <summary>
    /// Whether the caller's team is the recorded holder
    /// </summary>
    [Required]
    public bool IsYou { get; set; }

    /// <summary>
    /// Last functional verdict: Ok, Mumble, Offline, InternalError or null
    /// </summary>
    public string? Status { get; set; }

    public DateTimeOffset? CheckedAt { get; set; }

    /// <summary>
    /// How to reach the hill: host:port, or a container id when served by the platform proxy
    /// </summary>
    public string? Entry { get; set; }

    [Required]
    public int LastRefreshRound { get; set; }
}

/// <summary>
/// King of the Hill scoreboard
/// </summary>
[MemoryPackable]
public partial class KoHScoreboardModel
{
    [Required]
    public int LatestRound { get; set; }

    public DateTimeOffset? CurrentRoundEndsAt { get; set; }

    [Required]
    public int RefreshTicks { get; set; }

    [Required]
    public List<KoHScoreboardHill> Hills { get; set; } = [];

    [Required]
    public List<KoHTeamScoreRow> Teams { get; set; } = [];

    [Required]
    public int TickSeconds { get; set; }
}

[MemoryPackable]
public partial class KoHScoreboardHill
{
    [Required]
    public int ChallengeId { get; set; }

    [Required]
    public string Title { get; set; } = string.Empty;

    public string? CurrentHolderTeamName { get; set; }

    public string? LastCheckStatus { get; set; }

    [Required]
    public int LastRefreshRound { get; set; }

    [Required]
    public ChallengeCategory Category { get; set; }

    [Required]
    public KoHMode KoHMode { get; set; }

    public DateTimeOffset? LastReportAt { get; set; }
}

[MemoryPackable]
public partial class KoHTeamScoreRow
{
    [Required]
    public int Rank { get; set; }

    [Required]
    public int TeamId { get; set; }

    [Required]
    public string TeamName { get; set; } = string.Empty;

    public string? Division { get; set; }

    [Required]
    public decimal Total { get; set; }

    /// <summary>
    /// One entry per hill, in the same order as the board's hills
    /// </summary>
    [Required]
    public List<KoHHillScore> Hills { get; set; } = [];

    public string? Avatar { get; set; }
}

[MemoryPackable]
public partial class KoHHillScore
{
    [Required]
    public int ChallengeId { get; set; }

    /// <summary>
    /// Earned - Penalty
    /// </summary>
    [Required]
    public decimal Points { get; set; }

    [Required]
    public decimal Earned { get; set; }

    [Required]
    public decimal Penalty { get; set; }

    [Required]
    public int TicksHeld { get; set; }

    [Required]
    public bool IsCurrentHolder { get; set; }

    /// <summary>
    /// Ticks that cost this team a broken-hill penalty
    /// </summary>
    [Required]
    public int BrokenTicks { get; set; }
}

/// <summary>
/// Admin view of every hill of a game and the hold-points leaderboard
/// </summary>
public class KoHAdminStateModel
{
    [Required]
    public int LatestRound { get; set; }

    [Required]
    public int RefreshTicks { get; set; }

    [Required]
    public int TickSeconds { get; set; }

    [Required]
    public double HoldPointsPerTick { get; set; }

    /// <summary>
    /// Every hill of the game, including disabled ones
    /// </summary>
    [Required]
    public List<KoHAdminHillModel> Hills { get; set; } = [];

    [Required]
    public List<KoHTeamScoreRow> Teams { get; set; } = [];
}

public class KoHAdminHillModel
{
    [Required]
    public int ChallengeId { get; set; }

    [Required]
    public string Title { get; set; } = string.Empty;

    [Required]
    public bool IsEnabled { get; set; }

    [Required]
    public KoHMode KoHMode { get; set; }

    public string? ContainerIp { get; set; }

    public int? ContainerPort { get; set; }

    /// <summary>
    /// Last functional verdict: Ok, Mumble, Offline, InternalError or null
    /// </summary>
    public string? LastCheckStatus { get; set; }

    public string? CurrentHolderTeamName { get; set; }

    [Required]
    public int LastRefreshRound { get; set; }
}

/// <summary>
/// Cumulative King of the Hill score per team over the rounds
/// </summary>
[MemoryPackable]
public partial class KoHTimelineModel
{
    [Required]
    public string Scope { get; set; } = "Classic";

    [Required]
    public List<KoHTeamTimeline> Teams { get; set; } = [];
}

[MemoryPackable]
public partial class KoHTeamTimeline
{
    [Required]
    public int TeamId { get; set; }

    [Required]
    public string TeamName { get; set; } = string.Empty;

    public string? Division { get; set; }

    [Required]
    public List<KoHTimelinePoint> Items { get; set; } = [];
}

[MemoryPackable]
public partial class KoHTimelinePoint
{
    [Required]
    public int Round { get; set; }

    [Required]
    public DateTimeOffset Time { get; set; }

    [Required]
    public decimal Score { get; set; }
}
