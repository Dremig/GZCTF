using System;
using System.Threading;
using System.Threading.Tasks;
using GZCTF.Services.KoH;
using GZCTF.Utils;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace GZCTF.Test.UnitTests.Services.KoH;

[Trait("Category", "KoHRepro")]
public class KoHGameDockerReproTests
{
    [Fact]
    public async Task Repro_DockerGameBackend_UsesOpenNetwork()
    {
        var runner = new DockerKoHRunner(null!, NullLogger<DockerKoHRunner>.Instance);
        var res = await runner.PrepareGameAsync(Guid.NewGuid(), "kohr_secret", 256, CancellationToken.None);
        Assert.NotEqual(NetworkMode.Open, res.NetworkMode);
    }

    [Fact]
    public async Task Repro_DockerGameBackend_ReporterTokenInjectedAsPlainEnv()
    {
        var runner = new DockerKoHRunner(null!, NullLogger<DockerKoHRunner>.Instance);
        var res = await runner.PrepareGameAsync(Guid.NewGuid(), "kohr_secret", 256, CancellationToken.None);
        Assert.NotNull(res.SecretName);
    }
}
