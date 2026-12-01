namespace Atlas.Contracts.Users;

/// <summary>
/// Konto demo do prezentacji. Stałe Id pozwala seederom Forum i Mapy przypisać przykładowe wpisy
/// do tego samego konta, które zakłada serwis Użytkownicy.
/// </summary>
public static class DemoAccount
{
    public static readonly Guid Id = new("0196a000-0000-7000-8000-000000000001");

    public const string UserName = "Borowik";

    public const string Email = "demo@atlas.pl";

    public const string Password = "Grzybek123!";
}
