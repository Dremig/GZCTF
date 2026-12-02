using System.Globalization;
using System.Text.RegularExpressions;
using GZCTF.Models.Data;

namespace GZCTF.Utils;

public static partial class KoHGameScoring
{
    public const int Precision = 4;
    public const decimal MaxAbsolutePoints = 1_000_000_000m;
    public const decimal MaxAbsoluteTotal = 1_000_000_000_000m;

    public static bool IsValidRoundId(string? roundId) =>
        roundId is not null && RoundIdRegex().IsMatch(roundId);

    public static bool HasValidPrecision(decimal value) => value == decimal.Round(value, Precision);

    public static bool IsValidConfiguration(GameChallenge challenge) =>
        IsValidConfiguration(challenge.KoHGameHighPoints, challenge.KoHGameLowPoints,
            challenge.KoHGameDecay, challenge.KoHGameRankLimit);

    public static bool IsValidConfiguration(decimal high, decimal low, decimal decay, int? rankLimit) =>
        high >= low && low >= 0 && high <= MaxAbsolutePoints &&
        decay is >= 0 and <= 1 && rankLimit is null or > 0 &&
        HasValidPrecision(high) && HasValidPrecision(low) && HasValidPrecision(decay);

    public static decimal Normalize(decimal value) => value == 0
        ? 0.0000m
        : decimal.Parse(value.ToString("0.0000", CultureInfo.InvariantCulture), CultureInfo.InvariantCulture);

    public static decimal CalculateRankPoints(int rank, KoHGameRun run) =>
        CalculateRankPoints(rank, run.HighPoints, run.LowPoints, run.Decay, run.RankLimit);

    public static decimal CalculateRankPoints(int rank, decimal high, decimal low, decimal decay, int? rankLimit)
    {
        if (rank <= 0)
            throw new ArgumentOutOfRangeException(nameof(rank));

        if (rankLimit is int limit && rank > limit)
            return 0.0000m;

        var points = rank == 1
            ? high
            : low + (high - low) * DecimalPow(decay, rank - 1);

        return Normalize(decimal.Round(points, Precision, MidpointRounding.AwayFromZero));
    }

    private static decimal DecimalPow(decimal value, int exponent)
    {
        decimal result = 1;
        var power = (uint)exponent;

        while (power > 0)
        {
            if ((power & 1) != 0)
                result *= value;

            power >>= 1;
            if (power > 0)
                value *= value;
        }

        return result;
    }

    [GeneratedRegex("^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$", RegexOptions.CultureInvariant)]
    private static partial Regex RoundIdRegex();
}
