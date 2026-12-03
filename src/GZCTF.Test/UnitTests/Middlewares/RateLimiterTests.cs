using System.Net;
using GZCTF.Middlewares;
using Microsoft.AspNetCore.Http;
using Xunit;

namespace GZCTF.Test.UnitTests.Middlewares;

public class RateLimiterTests
{
    [Fact]
    public void KoHRequests_PartitionByAddressInsteadOfPresentedBearer()
    {
        var first = CreateKoHContext("kohr_first");
        var second = CreateKoHContext("kohr_second");

        var firstPartition = RateLimiter.GetPartition(first);
        var secondPartition = RateLimiter.GetPartition(second);

        Assert.Equal("koh:203.0.113.10", firstPartition.PartitionKey);
        Assert.Equal(firstPartition.PartitionKey, secondPartition.PartitionKey);
    }

    private static DefaultHttpContext CreateKoHContext(string bearer)
    {
        var context = new DefaultHttpContext();
        context.Request.Path = "/api/koh/results/main";
        context.Request.Headers.Authorization = $"Bearer {bearer}";
        context.Connection.RemoteIpAddress = IPAddress.Parse("203.0.113.10");
        return context;
    }
}
