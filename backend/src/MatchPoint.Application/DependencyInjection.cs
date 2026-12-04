using FluentValidation;
using MatchPoint.Application.Interfaces;
using MatchPoint.Application.Services;
using Microsoft.Extensions.DependencyInjection;

namespace MatchPoint.Application;

public static class DependencyInjection
{
    public static IServiceCollection AddApplication(this IServiceCollection services)
    {
        services.AddValidatorsFromAssembly(typeof(DependencyInjection).Assembly);
        services.AddSingleton<IMatchScoringEngine, MatchScoringEngine>();
        return services;
    }
}
