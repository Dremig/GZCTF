using System.Collections.Generic;
using System.ComponentModel.DataAnnotations;
using System.Linq;
using System.Reflection;
using GZCTF.Controllers;
using GZCTF.Models;
using GZCTF.Models.Request.Game;
using Microsoft.AspNetCore.Mvc;
using Xunit;

namespace GZCTF.Test.UnitTests.Models;

public class KoHGameRequestTests
{
    [Fact]
    public void Report_RejectsMoreResultsThanTheProtocolLimit()
    {
        var request = new KoHGameReportRequest
        {
            Revision = 1,
            Results = Enumerable.Range(1, Limits.MaxKoHGameReportResults + 1)
                .Select(id => new KoHGameReportItem { ParticipationId = id, Score = 0 })
                .ToList()
        };

        var validation = new List<ValidationResult>();
        var valid = Validator.TryValidateObject(
            request, new ValidationContext(request), validation, validateAllProperties: true);

        Assert.False(valid);
        Assert.Contains(validation, result =>
            result.MemberNames.Contains(nameof(KoHGameReportRequest.Results)));
    }

    [Fact]
    public void TeamVerification_RejectsOversizedTokens()
    {
        var request = new KoHTeamVerificationRequest
        {
            TeamToken = new string('a', Limits.MaxKoHTeamTokenLength + 1)
        };

        var validation = new List<ValidationResult>();
        var valid = Validator.TryValidateObject(
            request, new ValidationContext(request), validation, validateAllProperties: true);

        Assert.False(valid);
        Assert.Contains(validation, result =>
            result.MemberNames.Contains(nameof(KoHTeamVerificationRequest.TeamToken)));
    }

    [Theory]
    [InlineData(nameof(KoHController.Report))]
    [InlineData(nameof(KoHController.VerifyTeam))]
    public void Endpoints_HaveDedicatedRequestSizeLimits(string methodName)
    {
        var method = typeof(KoHController).GetMethod(methodName);

        Assert.NotNull(method);
        Assert.NotNull(method.GetCustomAttribute<RequestSizeLimitAttribute>());
    }
}
