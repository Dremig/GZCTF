using System.Net;
using System.Net.Http.Headers;
using System.Net.Http.Json;
using System.Text.Json;
using GZCTF.Integration.Test.Base;
using GZCTF.Models;
using GZCTF.Models.Data;
using GZCTF.Models.Request.Account;
using GZCTF.Models.Request.Game;
using GZCTF.Repositories.Interface;
using GZCTF.Services.KoH;
using GZCTF.Utils;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Xunit;

namespace GZCTF.Integration.Test.Tests.Api;

[Collection(nameof(IntegrationTestCollection))]
public class ChallengeModeMatrixTests(GZCTFApplicationFactory factory)
{
    [Fact]
    public async Task OrdinaryStaticAndContainerChallenges_WorkInTheSameGame()
    {
        var user = await TestDataSeeder.CreateUserAsync(factory.Services, TestDataSeeder.RandomName(), "User@Pass123");
        var team = await TestDataSeeder.CreateTeamAsync(factory.Services, user.Id, TestDataSeeder.RandomName());
        var game = await TestDataSeeder.CreateGameAsync(factory.Services, TestDataSeeder.RandomName());
        var staticChallenge = await TestDataSeeder.CreateStaticChallengeAsync(factory.Services, game.Id,
            "Static challenge", "flag{matrix-static}");

        int containerChallengeId;
        await using (var scope = factory.Services.CreateAsyncScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var challenge = new GameChallenge
            {
                GameId = game.Id,
                Title = "Container challenge",
                Type = ChallengeType.DynamicContainer,
                IsEnabled = true,
                ContainerImage = "ghcr.io/gzctf/challenge-base/echo:latest",
                ExposePort = 70,
                MemoryLimit = 128,
                CPUCount = 1,
                StorageLimit = 128
            };
            db.GameChallenges.Add(challenge);
            await db.SaveChangesAsync();
            containerChallengeId = challenge.Id;
        }

        await TestDataSeeder.JoinGameAsync(factory.Services, game.Id, team.Id, user.Id);

        using var client = factory.CreateClient();
        (await client.PostAsJsonAsync("/api/Account/LogIn",
            new LoginModel { UserName = user.UserName, Password = "User@Pass123" })).EnsureSuccessStatusCode();

        var staticSubmit = await client.PostAsJsonAsync($"/api/Game/{game.Id}/Challenges/{staticChallenge.Id}",
            new FlagSubmitModel { Flag = "flag{matrix-static}" });
        staticSubmit.EnsureSuccessStatusCode();
        await Task.Delay(300);
        var submissionId = await staticSubmit.Content.ReadFromJsonAsync<int>();
        var status = await client.GetFromJsonAsync<AnswerResult>(
            $"/api/Game/{game.Id}/Challenges/{staticChallenge.Id}/Status/{submissionId}");
        Assert.Equal(AnswerResult.Accepted, status);

        var container = await client.PostAsync($"/api/Game/{game.Id}/Container/{containerChallengeId}", null);
        container.EnsureSuccessStatusCode();
        using var containerJson = await JsonDocument.ParseAsync(await container.Content.ReadAsStreamAsync());
        Assert.False(string.IsNullOrWhiteSpace(containerJson.RootElement.GetProperty("entry").GetString()));
    }

    [Fact]
    public async Task ClassicKoH_ScoreAndTokenRemainCompatible()
    {
        var user = await TestDataSeeder.CreateUserAsync(factory.Services, TestDataSeeder.RandomName(), "User@Pass123");
        var team = await TestDataSeeder.CreateTeamAsync(factory.Services, user.Id, TestDataSeeder.RandomName());
        var game = await TestDataSeeder.CreateGameAsync(factory.Services, TestDataSeeder.RandomName());
        var participation = await TestDataSeeder.JoinGameAsync(factory.Services, game.Id, team.Id, user.Id);

        await using var scope = factory.Services.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
        var repository = scope.ServiceProvider.GetRequiredService<IKoHRepository>();
        var gameEntity = await db.Games.SingleAsync(g => g.Id == game.Id);
        var now = DateTimeOffset.UtcNow;
        var challenge = new GameChallenge
        {
            GameId = game.Id,
            Title = "Classic KoH",
            Type = ChallengeType.KingOfTheHill,
            KoHMode = KoHMode.Classic,
            IsEnabled = true,
            ContainerImage = "ghcr.io/gzctf/challenge-base/echo:latest",
            ExposePort = 70
        };
        var round = new KoHRound
        {
            GameId = game.Id,
            Number = 1,
            StartedAt = now.AddMinutes(-1),
            EndsAt = now.AddMinutes(1)
        };
        db.GameChallenges.Add(challenge);
        db.KoHRounds.Add(round);
        await db.SaveChangesAsync();

        db.KoHTokens.Add(new()
        {
            ParticipationId = participation.Id,
            RoundId = round.Id,
            RoundNumber = 1,
            Token = "koh_classic_matrix",
            IssuedAt = now
        });
        db.KoHControlResults.Add(new()
        {
            GameId = game.Id,
            ChallengeId = challenge.Id,
            RoundId = round.Id,
            ControllingParticipationId = participation.Id,
            Status = KoHCheckStatus.Ok,
            HoldCredit = 7,
            Penalty = 2,
            CheckedAt = now
        });
        await db.SaveChangesAsync();

        var token = await repository.GetToken(gameEntity, participation.Id);
        Assert.Equal("koh_classic_matrix", token.Token);

        var board = await repository.GetScoreboard(gameEntity);
        Assert.Equal(5m, board.Teams.Single(t => t.TeamId == team.Id).Total);
        var hill = board.Hills.Single(h => h.ChallengeId == challenge.Id);
        Assert.Equal(KoHMode.Classic, hill.KoHMode);
        Assert.Null(hill.LastReportAt);
    }

    [Fact]
    public async Task GameModes_SupportAllResultAndSettlementCombinations()
    {
        var userOne = await TestDataSeeder.CreateUserAsync(factory.Services, TestDataSeeder.RandomName(), "User@Pass123");
        var userTwo = await TestDataSeeder.CreateUserAsync(factory.Services, TestDataSeeder.RandomName(), "User@Pass123");
        var teamOne = await TestDataSeeder.CreateTeamAsync(factory.Services, userOne.Id, TestDataSeeder.RandomName());
        var teamTwo = await TestDataSeeder.CreateTeamAsync(factory.Services, userTwo.Id, TestDataSeeder.RandomName());
        var game = await TestDataSeeder.CreateGameAsync(factory.Services, TestDataSeeder.RandomName());
        var one = await TestDataSeeder.JoinGameAsync(factory.Services, game.Id, teamOne.Id, userOne.Id);
        var two = await TestDataSeeder.JoinGameAsync(factory.Services, game.Id, teamTwo.Id, userTwo.Id);

        var challengeIds = new Dictionary<(KoHGameResultType Result, KoHGameSettlement Settlement), int>();
        await using (var scope = factory.Services.CreateAsyncScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var participationOne = await db.Participations.SingleAsync(p => p.Id == one.Id);
            var participationTwo = await db.Participations.SingleAsync(p => p.Id == two.Id);
            participationOne.Token = Guid.NewGuid().ToString("N");
            participationTwo.Token = Guid.NewGuid().ToString("N");

            foreach (var resultType in new[] { KoHGameResultType.Rank, KoHGameResultType.Score })
                foreach (var settlement in new[] { KoHGameSettlement.Snapshot, KoHGameSettlement.RoundSum })
                {
                    var challenge = new GameChallenge
                    {
                        GameId = game.Id,
                        Title = $"{resultType}-{settlement}",
                        Type = ChallengeType.KingOfTheHill,
                        KoHMode = KoHMode.Game,
                        KoHGameResultType = resultType,
                        KoHGameSettlement = settlement,
                        IsEnabled = true,
                        ContainerImage = "gzctf/koh-game-demo:local",
                        ExposePort = 8080
                    };
                    db.GameChallenges.Add(challenge);
                    await db.SaveChangesAsync();
                    challengeIds[(resultType, settlement)] = challenge.Id;
                }

            await db.SaveChangesAsync();
        }

        await AssertGameScenario(challengeIds[(KoHGameResultType.Rank, KoHGameSettlement.Snapshot)],
            one.Id, two.Id, "main",
            new[]
            {
                new { revision = 1, results = new[] { new { participationId = one.Id, rank = 1 }, new { participationId = two.Id, rank = 2 } } }
            },
            100m, 80m);

        await AssertGameScenario(challengeIds[(KoHGameResultType.Rank, KoHGameSettlement.RoundSum)],
            one.Id, two.Id, null,
            new[]
            {
                new { revision = 1, results = new[] { new { participationId = one.Id, rank = 1 }, new { participationId = two.Id, rank = 2 } } },
                new { revision = 1, results = new[] { new { participationId = one.Id, rank = 2 }, new { participationId = two.Id, rank = 1 } } }
            },
            180m, 180m,
            new[] { "round-1", "round-2" });

        await AssertGameScenario(challengeIds[(KoHGameResultType.Score, KoHGameSettlement.Snapshot)],
            one.Id, two.Id, "main",
            new[]
            {
                new { revision = 1, results = new[] { new { participationId = one.Id, score = 10 }, new { participationId = two.Id, score = 20 } } },
                new { revision = 2, results = new[] { new { participationId = one.Id, score = 15 } } }
            },
            15m, 0m);

        await AssertGameScenario(challengeIds[(KoHGameResultType.Score, KoHGameSettlement.RoundSum)],
            one.Id, two.Id, null,
            new[]
            {
                new { revision = 1, results = new[] { new { participationId = one.Id, score = 10 }, new { participationId = two.Id, score = 20 } } },
                new { revision = 1, results = new[] { new { participationId = one.Id, score = 5 }, new { participationId = two.Id, score = 7 } } }
            },
            15m, 27m,
            new[] { "round-1", "round-2" });

        await using (var scope = factory.Services.CreateAsyncScope())
        {
            var db = scope.ServiceProvider.GetRequiredService<AppDbContext>();
            var defaults = new GameChallenge
            {
                GameId = game.Id,
                Title = "default Game settings",
                Type = ChallengeType.KingOfTheHill,
                KoHMode = KoHMode.Game,
                IsEnabled = false
            };
            Assert.Equal(KoHGameResultType.Rank, defaults.KoHGameResultType);
            Assert.Equal(KoHGameSettlement.RoundSum, defaults.KoHGameSettlement);
            db.GameChallenges.Add(defaults);
            await db.SaveChangesAsync();
            Assert.Equal(KoHGameSettlement.RoundSum,
                (await db.GameChallenges.SingleAsync(c => c.Id == defaults.Id)).KoHGameSettlement);
        }
    }

    private async Task AssertGameScenario(int challengeId, int participationOne, int participationTwo,
        string? fixedRoundId, object[] reports, decimal expectedOne, decimal expectedTwo, string[]? roundIds = null)
    {
        string reporter;
        await using (var scope = factory.Services.CreateAsyncScope())
        {
            var service = scope.ServiceProvider.GetRequiredService<IKoHGameService>();
            var run = await service.EnsureRunAsync(challengeId);
            reporter = service.GetReporterToken(run);
        }

        using var client = factory.CreateClient();
        client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", reporter);

        for (var index = 0; index < reports.Length; index++)
        {
            var roundId = fixedRoundId ?? roundIds![index];
            var response = await client.PutAsJsonAsync($"/api/koh/results/{roundId}", reports[index]);
            response.EnsureSuccessStatusCode();
        }

        await using var verifyScope = factory.Services.CreateAsyncScope();
        var repository = verifyScope.ServiceProvider.GetRequiredService<IKoHRepository>();
        Assert.Equal(expectedOne, (await repository.GetGameChallenge(challengeId, participationOne))!.Score);
        Assert.Equal(expectedTwo, (await repository.GetGameChallenge(challengeId, participationTwo))!.Score);
    }
}
