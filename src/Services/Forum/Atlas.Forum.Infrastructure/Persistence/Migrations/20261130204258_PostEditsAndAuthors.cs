using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace Atlas.Forum.Infrastructure.Persistence.Migrations
{
    /// <inheritdoc />
    public partial class PostEditsAndAuthors : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<DateTimeOffset>(
                name: "EditedAt",
                schema: "forum",
                table: "posts",
                type: "timestamp with time zone",
                nullable: true);

            migrationBuilder.CreateIndex(
                name: "IX_threads_AuthorId",
                schema: "forum",
                table: "threads",
                column: "AuthorId");

            migrationBuilder.CreateIndex(
                name: "IX_posts_AuthorId",
                schema: "forum",
                table: "posts",
                column: "AuthorId");
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropIndex(
                name: "IX_threads_AuthorId",
                schema: "forum",
                table: "threads");

            migrationBuilder.DropIndex(
                name: "IX_posts_AuthorId",
                schema: "forum",
                table: "posts");

            migrationBuilder.DropColumn(
                name: "EditedAt",
                schema: "forum",
                table: "posts");
        }
    }
}
