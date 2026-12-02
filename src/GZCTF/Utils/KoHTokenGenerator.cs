using System.Security.Cryptography;

namespace GZCTF.Utils;

internal static class KoHTokenGenerator
{
    private const int RandomBytes = 32;

    public static string CreateControlToken() => Create("koh_");

    public static string CreateReporterToken() => Create("kohr_");

    private static string Create(string prefix) =>
        $"{prefix}{Convert.ToBase64String(RandomNumberGenerator.GetBytes(RandomBytes))
            .TrimEnd('=').Replace('+', '-').Replace('/', '_')}";
}
