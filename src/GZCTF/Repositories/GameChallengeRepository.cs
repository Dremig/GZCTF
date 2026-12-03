using GZCTF.Models.Request.Edit;
using GZCTF.Repositories.Interface;
using GZCTF.Services.Container.Manager;
using GZCTF.Services.KoH;
using Microsoft.EntityFrameworkCore;

namespace GZCTF.Repositories;

public class GameChallengeRepository(
    AppDbContext context,
    IBlobRepository blobRepository,
    IContainerManager containerManager,
    IKoHRunner kohRunner
) : RepositoryBase(context),
    IGameChallengeRepository
{
    public async Task AddFlags(GameChallenge challenge, FlagCreateModel[] models, CancellationToken token = default)
    {
        foreach (var model in models)
        {
            var attachment = model.ToAttachment(await blobRepository.GetBlobByHash(model.FileHash, token));

            challenge.Flags.Add(new() { Flag = model.Flag, Challenge = challenge, Attachment = attachment });
        }

        await SaveAsync(token);
    }

    public async Task<GameChallenge> CreateChallenge(Game game, GameChallenge challenge,
        CancellationToken token = default)
    {
        await Context.AddAsync(challenge, token);
        game.Challenges.Add(challenge);
        await SaveAsync(token);
        return challenge;
    }

    public async Task<bool> EnsureInstances(GameChallenge challenge, Game game, CancellationToken token = default)
    {
        var newInstances = Context.Participations
            .Where(p => p.GameId == game.Id && !Context.Set<GameInstance>()
                .Where(gi => gi.ChallengeId == challenge.Id)
                .Select(gi => gi.ParticipationId).Contains(p.Id)
            )
            .Select(p => new GameInstance { ParticipationId = p.Id, ChallengeId = challenge.Id })
            .ToList();

        if (newInstances.Count == 0)
            return false;

        await Context.Set<GameInstance>().AddRangeAsync(newInstances, token);
        await SaveAsync(token);

        return true;
    }

    public Task<GameChallenge?> GetChallenge(int gameId, int id, CancellationToken token = default)
        => Context.GameChallenges
            .Where(c => c.Id == id && c.GameId == gameId).FirstOrDefaultAsync(token);

    public Task LoadFlags(GameChallenge challenge, CancellationToken token = default) =>
        Context.Entry(challenge).Collection(c => c.Flags).LoadAsync(token);

    public Task<GameChallenge[]> GetChallenges(int gameId, CancellationToken token = default) =>
        Context.GameChallenges
            .Where(c => c.GameId == gameId).OrderBy(c => c.Id).ToArrayAsync(token);

    public Task<GameChallenge[]> GetChallengesWithTrafficCapturing(int gameId, CancellationToken token = default) =>
        Context.GameChallenges.IgnoreAutoIncludes().Where(c => c.GameId == gameId && c.EnableTrafficCapture)
            .ToArrayAsync(token);

    public async Task RemoveChallenge(GameChallenge challenge, bool save = true, CancellationToken token = default)
    {
        await using var transaction = save && Context.Database.CurrentTransaction is null
            ? await Context.Database.BeginTransactionAsync(token)
            : null;

        await blobRepository.DeleteAttachment(challenge.Attachment, token);

        await LoadFlags(challenge, token);

        // only dynamic attachment challenge's flag contexts have attachment
        if (challenge.Type == ChallengeType.DynamicAttachment)
            foreach (var flag in challenge.Flags)
                await blobRepository.DeleteAttachment(flag.Attachment, token);

        if (challenge.Type.IsKingOfTheHill())
        {
            var gameRuns = await Context.KoHGameRuns
                .Include(r => r.Container)
                .Where(r => r.ChallengeId == challenge.Id)
                .ToArrayAsync(token);

            foreach (var run in gameRuns)
            {
                if (run.Container is { } container)
                {
                    await containerManager.DestroyContainerAsync(container, token);
                    run.Container = null;
                    run.ContainerId = null;
                    Context.Containers.Remove(container);
                }

                if (run.ResourcesDeletedAt is null)
                {
                    await kohRunner.DeleteGameCredentialAsync(run.Id, token);
                    await kohRunner.DeleteGameVolumeAsync(run.Id, token);
                    run.ResourcesDeletedAt = DateTimeOffset.UtcNow;
                }
            }

            challenge.CurrentKoHGameRun = null;
            challenge.CurrentKoHGameRunId = null;
            Context.KoHGameRuns.RemoveRange(gameRuns);
            await Context.SaveChangesAsync(token);

            // Removing the challenge cascades to its Classic hill record; the reaper handles any
            // container which could not be destroyed immediately.
            await Context.Containers
                .Where(c => Context.KoHTargets.Any(t => t.ChallengeId == challenge.Id && t.ContainerId == c.Id))
                .ExecuteUpdateAsync(c => c.SetProperty(x => x.ExpectStopAt, DateTimeOffset.UtcNow), token);
        }

        Context.RemoveRange(challenge.Flags);
        Context.Remove(challenge);

        if (save)
        {
            await SaveAsync(token);
            if (transaction is not null)
                await transaction.CommitAsync(token);
        }
    }

    public async Task<TaskStatus> RemoveFlag(GameChallenge challenge, int flagId, CancellationToken token = default)
    {
        var flag = await Context.FlagContexts
            .FirstOrDefaultAsync(f => f.Challenge == challenge && f.Id == flagId, token);

        if (flag is null)
            return TaskStatus.NotFound;

        await blobRepository.DeleteAttachment(flag.Attachment, token);

        Context.Remove(flag);

        await SaveAsync(token);

        // If there are no more flags, disable the challenge
        if (!await Context.FlagContexts.AnyAsync(f => f.Challenge == challenge, token))
        {
            challenge.IsEnabled = false;
            await SaveAsync(token);
        }

        return TaskStatus.Success;
    }

    public async Task UpdateAttachment(GameChallenge challenge, AttachmentCreateModel model,
        CancellationToken token = default)
    {
        var attachment = model.ToAttachment(await blobRepository.GetBlobByHash(model.FileHash, token));

        await blobRepository.DeleteAttachment(challenge.Attachment, token);

        if (attachment is not null)
            await Context.AddAsync(attachment, token);

        challenge.Attachment = attachment;

        await SaveAsync(token);
    }
}
