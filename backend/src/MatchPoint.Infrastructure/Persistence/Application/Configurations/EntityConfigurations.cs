using MatchPoint.Domain.Entities;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata.Builders;

namespace MatchPoint.Infrastructure.Persistence.Application.Configurations;

public class UserProfileConfiguration : IEntityTypeConfiguration<UserProfile>
{
    public void Configure(EntityTypeBuilder<UserProfile> builder)
    {
        builder.ToTable("UserProfiles");
        builder.HasKey(x => x.Id);

        builder.Property(x => x.FullName).HasMaxLength(200).IsRequired();
        builder.Property(x => x.ExperienceLevel).HasMaxLength(50);
        builder.Property(x => x.PreferredLocation).HasMaxLength(200);
        builder.Property(x => x.EducationLevel).HasMaxLength(200);
        builder.Property(x => x.AboutMe).HasMaxLength(2000);
        builder.Property(x => x.LinkedInUrl).HasMaxLength(500);
        builder.Property(x => x.PortfolioUrl).HasMaxLength(500);

        builder.HasIndex(x => x.UserId).IsUnique();

        builder.HasOne(x => x.User)
            .WithOne(u => u.Profile)
            .HasForeignKey<UserProfile>(x => x.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class UserSkillConfiguration : IEntityTypeConfiguration<UserSkill>
{
    public void Configure(EntityTypeBuilder<UserSkill> builder)
    {
        builder.ToTable("UserSkills");
        builder.HasKey(x => x.Id);

        builder.Property(x => x.SkillKey).HasMaxLength(128).IsRequired();
        builder.Property(x => x.SkillName).HasMaxLength(200).IsRequired();
        builder.Property(x => x.ProficiencyLevel).HasMaxLength(50);

        builder.HasIndex(x => new { x.UserId, x.SkillKey }).IsUnique();

        builder.HasOne(x => x.User)
            .WithMany(u => u.Skills)
            .HasForeignKey(x => x.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class UserPreferenceConfiguration : IEntityTypeConfiguration<UserPreference>
{
    public void Configure(EntityTypeBuilder<UserPreference> builder)
    {
        builder.ToTable("UserPreferences");
        builder.HasKey(x => x.Id);

        builder.Property(x => x.PreferredWorkModesJson).IsRequired();
        builder.Property(x => x.PreferredEmploymentTypesJson).IsRequired();
        builder.Property(x => x.PreferredOpportunityTypesJson).IsRequired();
        builder.Property(x => x.CareerInterestsJson).IsRequired();
        builder.Property(x => x.TargetRolesJson).IsRequired();
        builder.Property(x => x.PreferredCategoryKeysJson).IsRequired();

        builder.HasIndex(x => x.UserId).IsUnique();

        builder.HasOne(x => x.User)
            .WithOne(u => u.Preferences)
            .HasForeignKey<UserPreference>(x => x.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class SavedOpportunityConfiguration : IEntityTypeConfiguration<SavedOpportunity>
{
    public void Configure(EntityTypeBuilder<SavedOpportunity> builder)
    {
        builder.ToTable("SavedOpportunities");
        builder.HasKey(x => x.Id);

        builder.Property(x => x.OpportunityId).IsRequired();
        builder.Property(x => x.PrimarySourceListingId).IsRequired();
        builder.Property(x => x.Notes).HasMaxLength(2000);
        builder.Property(x => x.ApplicationStatus)
            .HasConversion<string>()
            .HasMaxLength(50)
            .IsRequired();

        builder.HasIndex(x => new { x.UserId, x.OpportunityId }).IsUnique();
        builder.HasIndex(x => new { x.UserId, x.PrimarySourceListingId });

        builder.HasOne(x => x.User)
            .WithMany(u => u.SavedOpportunities)
            .HasForeignKey(x => x.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}

public class RefreshTokenConfiguration : IEntityTypeConfiguration<RefreshToken>
{
    public void Configure(EntityTypeBuilder<RefreshToken> builder)
    {
        builder.ToTable("RefreshTokens");
        builder.HasKey(x => x.Id);

        builder.Property(x => x.Token).HasMaxLength(512);
        builder.Property(x => x.TokenHash).HasMaxLength(64);
        builder.Property(x => x.ReplacedByToken).HasMaxLength(512);
        builder.Property(x => x.ReplacedByTokenHash).HasMaxLength(64);

        builder.HasIndex(x => x.TokenHash).IsUnique();
        builder.HasIndex(x => x.UserId);

        builder.HasOne(x => x.User)
            .WithMany(u => u.RefreshTokens)
            .HasForeignKey(x => x.UserId)
            .OnDelete(DeleteBehavior.Cascade);
    }
}
