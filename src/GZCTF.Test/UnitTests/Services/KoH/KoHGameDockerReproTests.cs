using System;
using System.Threading;
using System.Threading.Tasks;
using GZCTF.Models.Internal;
using GZCTF.Services.KoH;
using GZCTF.Utils;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

namespace GZCTF.Test.UnitTests.Services.KoH;

[Trait("Category", "KoHRepro")]
public class KoHGameDockerReproTests
{
    [Theory]
    [InlineData(NetworkMode.Open)]
    [InlineData(NetworkMode.Isolated)]
    [InlineData(NetworkMode.Custom)]
    public async Task DockerGameBackend_UsesConfiguredNetworkMode(NetworkMode mode)
    {
        var runner = new DockerKoHRunner(
            null!,
            Options.Create(new KoHGameConfig { DockerNetworkMode = mode }),
            NullLogger<DockerKoHRunner>.Instance);

        var res = await runner.PrepareGameAsync(Guid.NewGuid(), "kohr_secret", 256, CancellationToken.None);
        Assert.Equal(mode, res.NetworkMode);
    }

    [Fact]
    public async Task DockerGameBackend_DefaultsToOpen()
    {
        var runner = new DockerKoHRunner(
            null!,
            Options.Create(new KoHGameConfig()),
            NullLogger<DockerKoHRunner>.Instance);

        var res = await runner.PrepareGameAsync(Guid.NewGuid(), "kohr_secret", 256, CancellationToken.None);
        Assert.Equal(NetworkMode.Open, res.NetworkMode);
    }
}
