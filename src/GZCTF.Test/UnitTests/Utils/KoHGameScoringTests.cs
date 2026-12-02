using System.Globalization;
using GZCTF.Utils;
using Xunit;

namespace GZCTF.Test.UnitTests.Utils;

public class KoHGameScoringTests
{
    [Theory]
    [InlineData(1, "100.0000")]
    [InlineData(2, "80.0000")]
    [InlineData(3, "64.0000")]
    [InlineData(4, "51.2000")]
    public void RankPoints_UsesTheFrozenExponentialCurve(int rank, string expected) =>
        Assert.Equal(decimal.Parse(expected, CultureInfo.InvariantCulture),
            KoHGameScoring.CalculateRankPoints(rank, 100, 0, 0.8m, null));

    [Fact]
    public void RankPoints_SameRankAlwaysHasSamePoints()
    {
        var first = KoHGameScoring.CalculateRankPoints(2, 100, 0, 0.8m, null);
        var tied = KoHGameScoring.CalculateRankPoints(2, 100, 0, 0.8m, null);
        Assert.Equal(first, tied);
    }

    [Theory]
    [InlineData(1, "100.0000")]
    [InlineData(2, "0.0000")]
    [InlineData(int.MaxValue, "0.0000")]
    public void RankPoints_AppliesRankLimit(int rank, string expected) =>
        Assert.Equal(decimal.Parse(expected, CultureInfo.InvariantCulture),
            KoHGameScoring.CalculateRankPoints(rank, 100, 0, 0.8m, 1));

    [Fact]
    public void RankPoints_RoundsMidpointAwayFromZero() =>
        Assert.Equal(0.1235m, KoHGameScoring.CalculateRankPoints(2, 1, 0, 0.12345m, null));

    [Theory]
    [InlineData("main", true)]
    [InlineData("Round-1.final_2", true)]
    [InlineData("", false)]
    [InlineData("-main", false)]
    [InlineData("main/other", false)]
    [InlineData("main with space", false)]
    public void RoundId_UsesTheProtocolGrammar(string roundId, bool valid) =>
        Assert.Equal(valid, KoHGameScoring.IsValidRoundId(roundId));

    [Theory]
    [InlineData("120.5000", true)]
    [InlineData("-2.0000", true)]
    [InlineData("1.23445", false)]
    public void ScorePrecision_RejectsMoreThanFourDecimalPlaces(string value, bool valid) =>
        Assert.Equal(valid, KoHGameScoring.HasValidPrecision(decimal.Parse(value, CultureInfo.InvariantCulture)));

    [Fact]
    public void Configuration_RequiresOrderedBoundedFixedPointValues()
    {
        Assert.True(KoHGameScoring.IsValidConfiguration(100, 0, 0.8m, 10));
        Assert.False(KoHGameScoring.IsValidConfiguration(1, 2, 0.8m, null));
        Assert.False(KoHGameScoring.IsValidConfiguration(100, 0, 1.1m, null));
        Assert.False(KoHGameScoring.IsValidConfiguration(100, 0, 0.8m, 0));
    }
}
