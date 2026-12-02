using GZCTF.Utils;
using Xunit;

namespace GZCTF.Test.UnitTests.Utils;

public class KoHTokenGeneratorTests
{
    [Fact]
    public void ControlToken_UsesTheSharedRandomEncoding()
    {
        var first = KoHTokenGenerator.CreateControlToken();
        var second = KoHTokenGenerator.CreateControlToken();

        Assert.StartsWith("koh_", first);
        Assert.Equal(47, first.Length);
        Assert.NotEqual(first, second);
        Assert.Matches("^koh_[A-Za-z0-9_-]{43}$", first);
    }

    [Fact]
    public void ReporterToken_UsesTheSharedRandomEncodingWithADistinctPrefix()
    {
        var token = KoHTokenGenerator.CreateReporterToken();

        Assert.StartsWith("kohr_", token);
        Assert.Equal(48, token.Length);
        Assert.Matches("^kohr_[A-Za-z0-9_-]{43}$", token);
    }
}
