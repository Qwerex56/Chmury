using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Atlas.Map.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class SpeciesDescriptionAndAuthorIndex : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<string>(
                name: "Description",
                schema: "map",
                table: "species",
                type: "character varying(2000)",
                maxLength: 2000,
                nullable: false,
                defaultValue: "");

            migrationBuilder.CreateIndex(
                name: "IX_findings_AuthorId",
                schema: "map",
                table: "findings",
                column: "AuthorId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_findings_AuthorId",
                schema: "map",
                table: "findings");

            migrationBuilder.DropColumn(
                name: "Description",
                schema: "map",
                table: "species");
        }
    }
}
