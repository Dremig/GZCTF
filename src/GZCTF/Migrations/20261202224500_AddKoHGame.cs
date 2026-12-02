using System;
using Microsoft.EntityFrameworkCore.Migrations;
using Npgsql.EntityFrameworkCore.PostgreSQL.Metadata;

#nullable disable

namespace GZCTF.Migrations;

public partial class AddKoHGame : Migration
{
    protected override void Up(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.AddColumn<Guid>(
            name: "CurrentKoHGameRunId",
            table: "GameChallenges",
            type: "uuid",
            nullable: true);

        migrationBuilder.AddColumn<decimal>(
            name: "KoHGameDecay",
            table: "GameChallenges",
            type: "numeric(18,4)",
            precision: 18,
            scale: 4,
            nullable: false,
            defaultValue: 0.8m);

        migrationBuilder.AddColumn<decimal>(
            name: "KoHGameHighPoints",
            table: "GameChallenges",
            type: "numeric(18,4)",
            precision: 18,
            scale: 4,
            nullable: false,
            defaultValue: 100m);

        migrationBuilder.AddColumn<decimal>(
            name: "KoHGameLowPoints",
            table: "GameChallenges",
            type: "numeric(18,4)",
            precision: 18,
            scale: 4,
            nullable: false,
            defaultValue: 0m);

        migrationBuilder.AddColumn<int>(
            name: "KoHGameRankLimit",
            table: "GameChallenges",
            type: "integer",
            nullable: true);

        migrationBuilder.AddColumn<byte>(
            name: "KoHGameResultType",
            table: "GameChallenges",
            type: "smallint",
            nullable: false,
            defaultValue: (byte)0);

        migrationBuilder.AddColumn<byte>(
            name: "KoHGameSettlement",
            table: "GameChallenges",
            type: "smallint",
            nullable: false,
            defaultValue: (byte)0);

        migrationBuilder.AddColumn<byte>(
            name: "KoHMode",
            table: "GameChallenges",
            type: "smallint",
            nullable: false,
            defaultValue: (byte)0);

        migrationBuilder.CreateTable(
            name: "KoHGameRuns",
            columns: table => new
            {
                Id = table.Column<Guid>(type: "uuid", nullable: false),
                ChallengeId = table.Column<int>(type: "integer", nullable: false),
                ScoringVersion = table.Column<int>(type: "integer", nullable: false),
                ResultType = table.Column<byte>(type: "smallint", nullable: false),
                Settlement = table.Column<byte>(type: "smallint", nullable: false),
                HighPoints = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                LowPoints = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                Decay = table.Column<decimal>(type: "numeric(18,4)", precision: 18, scale: 4, nullable: false),
                RankLimit = table.Column<int>(type: "integer", nullable: true),
                ReporterTokenHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                ProtectedReporterToken = table.Column<string>(type: "text", nullable: false),
                CreatedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                ReporterUpdatedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                ReporterRevokedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                ReplacedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                InjectedDeadlineUtc = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                ContainerId = table.Column<Guid>(type: "uuid", nullable: true)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_KoHGameRuns", x => x.Id);
                table.ForeignKey(
                    name: "FK_KoHGameRuns_Containers_ContainerId",
                    column: x => x.ContainerId,
                    principalTable: "Containers",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.SetNull);
                table.ForeignKey(
                    name: "FK_KoHGameRuns_GameChallenges_ChallengeId",
                    column: x => x.ChallengeId,
                    principalTable: "GameChallenges",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        migrationBuilder.CreateTable(
            name: "KoHGameReports",
            columns: table => new
            {
                Id = table.Column<long>(type: "bigint", nullable: false)
                    .Annotation("Npgsql:ValueGenerationStrategy", NpgsqlValueGenerationStrategy.IdentityByDefaultColumn),
                RunId = table.Column<Guid>(type: "uuid", nullable: false),
                RoundId = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                Revision = table.Column<int>(type: "integer", nullable: false),
                ResultsJson = table.Column<string>(type: "text", nullable: false),
                ContentHash = table.Column<string>(type: "character varying(64)", maxLength: 64, nullable: false),
                AcceptedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false)
            },
            constraints: table =>
            {
                table.PrimaryKey("PK_KoHGameReports", x => x.Id);
                table.ForeignKey(
                    name: "FK_KoHGameReports_KoHGameRuns_RunId",
                    column: x => x.RunId,
                    principalTable: "KoHGameRuns",
                    principalColumn: "Id",
                    onDelete: ReferentialAction.Cascade);
            });

        migrationBuilder.CreateIndex(
            name: "IX_GameChallenges_CurrentKoHGameRunId",
            table: "GameChallenges",
            column: "CurrentKoHGameRunId",
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_KoHGameReports_RunId_RoundId",
            table: "KoHGameReports",
            columns: ["RunId", "RoundId"]);

        migrationBuilder.CreateIndex(
            name: "IX_KoHGameReports_RunId_RoundId_Revision",
            table: "KoHGameReports",
            columns: ["RunId", "RoundId", "Revision"],
            unique: true);

        migrationBuilder.CreateIndex(
            name: "IX_KoHGameRuns_ChallengeId",
            table: "KoHGameRuns",
            column: "ChallengeId");

        migrationBuilder.CreateIndex(
            name: "IX_KoHGameRuns_ContainerId",
            table: "KoHGameRuns",
            column: "ContainerId");

        migrationBuilder.CreateIndex(
            name: "IX_KoHGameRuns_ReporterTokenHash",
            table: "KoHGameRuns",
            column: "ReporterTokenHash",
            unique: true);

        migrationBuilder.AddForeignKey(
            name: "FK_GameChallenges_KoHGameRuns_CurrentKoHGameRunId",
            table: "GameChallenges",
            column: "CurrentKoHGameRunId",
            principalTable: "KoHGameRuns",
            principalColumn: "Id",
            onDelete: ReferentialAction.SetNull);
    }

    protected override void Down(MigrationBuilder migrationBuilder)
    {
        migrationBuilder.DropForeignKey(
            name: "FK_GameChallenges_KoHGameRuns_CurrentKoHGameRunId",
            table: "GameChallenges");

        migrationBuilder.DropTable(
            name: "KoHGameReports");

        migrationBuilder.DropTable(
            name: "KoHGameRuns");

        migrationBuilder.DropIndex(
            name: "IX_GameChallenges_CurrentKoHGameRunId",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "CurrentKoHGameRunId",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameDecay",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameHighPoints",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameLowPoints",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameRankLimit",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameResultType",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHGameSettlement",
            table: "GameChallenges");

        migrationBuilder.DropColumn(
            name: "KoHMode",
            table: "GameChallenges");
    }
}
