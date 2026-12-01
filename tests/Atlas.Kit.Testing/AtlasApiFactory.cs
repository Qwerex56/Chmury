using MassTransit;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.AspNetCore.TestHost;

namespace Atlas.Kit.Testing;

/// <summary>
/// Serwis .NET na prawdziwej bazie z <see cref="PostgisContainer"/> i z MassTransit w pamięci (test harness
/// zamiast RabbitMQ). <paramref name="configureBus"/> rejestruje konsumentów serwisu w harnessie.
/// </summary>
public class AtlasApiFactory<TProgram>(
    string connectionStringName,
    string connectionString,
    Action<IBusRegistrationConfigurator>? configureBus = null) : WebApplicationFactory<TProgram>
    where TProgram : class
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.UseEnvironment("Testing");
        builder.UseSetting($"ConnectionStrings:{connectionStringName}", connectionString);
        builder.UseSetting("Jwt:SigningKey", TestJwt.SigningKey);
        builder.ConfigureTestServices(services => services.AddMassTransitTestHarness(bus => configureBus?.Invoke(bus)));
    }
}
