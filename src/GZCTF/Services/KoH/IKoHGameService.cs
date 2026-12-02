using GZCTF.Models.Data;
using GZCTF.Models.Request.Game;

namespace GZCTF.Services.KoH;

public record KoHGameServiceResult<T>(T? Data, KoHGameError? Error, int Status)
{
    public static KoHGameServiceResult<T> Success(T data) => new(data, null, StatusCodes.Status200OK);

    public static KoHGameServiceResult<T> Failure(string code, int status, int? currentRevision = null) =>
        new(default, new(code, currentRevision), status);
}

public interface IKoHGameService
{
    Task<KoHGameServiceResult<KoHTeamVerificationModel>> VerifyTeamAsync(string? authorization,
        KoHTeamVerificationRequest request, CancellationToken token = default);

    Task<KoHGameServiceResult<KoHGameReportResponse>> ReportAsync(string? authorization, string roundId,
        KoHGameReportRequest request, CancellationToken token = default);

    Task<KoHGameRun> EnsureRunAsync(int challengeId, CancellationToken token = default);

    Task<KoHGameRun> ResetRunAsync(int challengeId, CancellationToken token = default);

    Task<string> RotateReporterAsync(int challengeId, CancellationToken token = default);

    Task RevokeReporterAsync(int challengeId, CancellationToken token = default);

    string GetReporterToken(KoHGameRun run);

    Task<bool> PrepareModeChangeAsync(GameChallenge challenge, KoHMode? newMode,
        CancellationToken token = default);
}
