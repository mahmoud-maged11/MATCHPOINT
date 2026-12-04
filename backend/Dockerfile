# Build stage
FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files first for layer caching
COPY src/MatchPoint.Domain/MatchPoint.Domain.csproj src/MatchPoint.Domain/
COPY src/MatchPoint.Application/MatchPoint.Application.csproj src/MatchPoint.Application/
COPY src/MatchPoint.Infrastructure/MatchPoint.Infrastructure.csproj src/MatchPoint.Infrastructure/
COPY src/MatchPoint.Api/MatchPoint.Api.csproj src/MatchPoint.Api/
COPY tests/MatchPoint.UnitTests/MatchPoint.UnitTests.csproj tests/MatchPoint.UnitTests/
COPY tests/MatchPoint.IntegrationTests/MatchPoint.IntegrationTests.csproj tests/MatchPoint.IntegrationTests/

RUN dotnet restore src/MatchPoint.Api/MatchPoint.Api.csproj --disable-parallel

# Copy full source and publish
COPY . .
RUN dotnet publish src/MatchPoint.Api/MatchPoint.Api.csproj -c Release -o /app/publish --no-restore

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app

EXPOSE 8080
ENV ASPNETCORE_URLS=http://+:8080

COPY --from=build /app/publish .
ENTRYPOINT ["dotnet", "MatchPoint.Api.dll"]
