using GZCTF.Models.Internal;
using GZCTF.Services.Container.Provider;
using Xunit;

namespace GZCTF.Test.UnitTests.Services.Container;

public class DockerMetadataTests
{
    [Fact]
    public void GetName_IsStableForTheSameWorkload()
    {
        var config = new ContainerConfig
        {
            Image = "registry.example/game:latest",
            GameId = 1,
            ChallengeId = 2,
            TeamId = "koh-game-2"
        };

        Assert.Equal(DockerMetadata.GetName(config), DockerMetadata.GetName(config));
    }

    [Fact]
    public void GetName_DistinguishesKoHChallengesUsingTheSameImage()
    {
        var first = new ContainerConfig
        {
            Image = "registry.example/game:latest",
            GameId = 1,
            ChallengeId = 2,
            TeamId = "koh-game-2"
        };
        var second = new ContainerConfig
        {
            Image = first.Image,
            GameId = first.GameId,
            ChallengeId = 3,
            TeamId = "koh-game-3"
        };

        Assert.NotEqual(DockerMetadata.GetName(first), DockerMetadata.GetName(second));
    }
}
